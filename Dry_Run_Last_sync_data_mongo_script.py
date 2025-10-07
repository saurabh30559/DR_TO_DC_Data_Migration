from pymongo import MongoClient, errors

# MongoDB URIs (replace with your actual hosts/ports)
DR_URI = "mongodb://10.27.4.149:27017/"
DC_URI = "mongodb://10.27.4.143:27017/"

DB_NAME = "compliance_db"
COLLECTION_NAME = "compliance_report"

BATCH_SIZE = 1000
DRY_RUN = True  # Set True to simulate without inserting


def connect(uri: str) -> MongoClient:
    """Connect to MongoDB and return the client."""
    return MongoClient(uri)


def get_last_sync_time(dc_coll):
    """
    Get the latest Report_creation_Time from DC.
    Returns None if DC has no documents yet.
    """
    last_doc = (
        dc_coll.find({"Report_creation_Time": {"$exists": True}})
        .sort("Report_creation_Time", -1)
        .limit(1)
    )
    docs = list(last_doc)
    return docs[0]["Report_creation_Time"] if docs else None


def insert_only_sync(dr_coll, dc_coll):
    """
    Insert docs present in DR but missing in DC
    (based on _id and Report_creation_Time).
    If DRY_RUN is True, just prints what would be inserted.
    """
    total_inserted = 0

    last_sync_time = get_last_sync_time(dc_coll)
    print(f"[INFO] Last sync time in DC: {last_sync_time}")

    # Query only new docs from DR
    query = {}
    if last_sync_time:
        query["Report_creation_Time"] = {"$gt": last_sync_time}

    cursor = dr_coll.find(query, no_cursor_timeout=True, batch_size=BATCH_SIZE)

    try:
        for dr_doc in cursor:
            _id = dr_doc["_id"]
            report_time = dr_doc.get("Report_creation_Time")

            # Check if doc already exists in DC
            exists = dc_coll.find_one({"_id": _id})
            if exists:
                continue

            if DRY_RUN:
                print(f"[DRY-RUN] Would insert doc _id={_id}, Report_creation_Time={report_time}")
            else:
                try:
                    dc_coll.insert_one(dr_doc)
                    total_inserted += 1
                    print(f"[SYNC] Inserted doc _id={_id}, Report_creation_Time={report_time}")
                except errors.DuplicateKeyError:
                    print(f"[SKIP] Duplicate doc _id={_id}, already exists in DC")
                    pass
    finally:
        cursor.close()

    return total_inserted if not DRY_RUN else 0


def main():
    dr_client = connect(DR_URI)
    dc_client = connect(DC_URI)

    dr_coll = dr_client[DB_NAME][COLLECTION_NAME]
    dc_coll = dc_client[DB_NAME][COLLECTION_NAME]

    inserted = insert_only_sync(dr_coll, dc_coll)
    if DRY_RUN:
        print("[DONE] Dry-run complete. No documents were inserted.")
    else:
        print(f"[DONE] {COLLECTION_NAME} sync complete: inserted {inserted} docs.")

    dr_client.close()
    dc_client.close()


if __name__ == "__main__":
    main()

