from pymongo import MongoClient, errors
from datetime import datetime
from typing import Iterable, List

# ---------------- CONFIGURATION ----------------
DR_URI = "mongodb://10.27.4.149:27017/compliance_db"   # Source (DR)
DC_URI = "mongodb://10.27.4.143:27017/compliance_db"   # Target (DC)

COLLECTION_NAME = "compliance_prod"
CUSTOMER_ID = "CUST001"

BATCH_SIZE = 1000

# ---------------- UTILITY FUNCTIONS ----------------
def connect(uri: str) -> MongoClient:
    """Connect to MongoDB instance."""
    return MongoClient(uri)

def chunker(iterable: Iterable, size: int) -> Iterable[List]:
    """Yield successive chunks from iterable."""
    batch = []
    for item in iterable:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch

def ensure_indexes(coll):
    """Ensure customer_id index exists for faster queries."""
    try:
        coll.create_index("customer_id")
        coll.create_index("created_at")
    except Exception:
        pass

def get_last_sync_time(dc_coll, customer_id):
    """
    Returns the maximum 'created_at' timestamp for a given customer in DC collection.
    If no documents exist, returns None.
    """
    last_doc = dc_coll.find({"customer_id": customer_id}) \
                      .sort("created_at", -1) \
                      .limit(1)
    last_doc = list(last_doc)
    if last_doc:
        return last_doc[0]["created_at"]
    return None

def dr_cursor_for_customer(dr_coll, customer_id, last_sync_time=None):
    """Get cursor for all docs for this customer in DR, optionally filtered by last_sync_time."""
    query = {"customer_id": customer_id}
    if last_sync_time:
        query["created_at"] = {"$gt": last_sync_time}
    return dr_coll.find(query, no_cursor_timeout=True, batch_size=BATCH_SIZE)

# ---------------- SYNC FUNCTION ----------------
def insert_only_sync(dr_coll, dc_coll, customer_id, last_sync_time=None) -> int:
    """
    Insert documents from DR to DC that are missing for the given customer.
    Returns number of inserted docs.
    """
    ensure_indexes(dc_coll)
    total_inserted = 0
    cursor = dr_cursor_for_customer(dr_coll, customer_id, last_sync_time)
    
    try:
        for dr_batch in chunker(cursor, BATCH_SIZE):
            # Map by _id
            dr_by_id = {doc["_id"]: doc for doc in dr_batch}
            id_list = list(dr_by_id.keys())

            # Find existing IDs in DC
            existing_ids = set(dc_coll.distinct(
                "_id", {"customer_id": customer_id, "_id": {"$in": id_list}}
            ))

            # Prepare docs to insert
            to_insert = [dr_by_id[_id] for _id in id_list if _id not in existing_ids]

            if not to_insert:
                continue

            try:
                result = dc_coll.insert_many(
                    to_insert, ordered=False, bypass_document_validation=True
                )
                total_inserted += len(result.inserted_ids)
            except errors.BulkWriteError as bwe:
                # Handle partial success if duplicates occur
                write_errors = bwe.details.get("writeErrors", [])
                dup_errors = sum(1 for e in write_errors if e.get("code") == 11000)
                inserted_count = len(to_insert) - dup_errors
                total_inserted += max(inserted_count, 0)
    finally:
        cursor.close()
    
    return total_inserted

# ---------------- MAIN ----------------
def main():
    dr_client = connect(DR_URI)
    dc_client = connect(DC_URI)

    dr_coll = dr_client.get_database()[COLLECTION_NAME]
    dc_coll = dc_client.get_database()[COLLECTION_NAME]

    # Dynamically fetch last sync timestamp
    last_sync_time = get_last_sync_time(dc_coll, CUSTOMER_ID)
    if last_sync_time:
        print(f"Last sync time for customer {CUSTOMER_ID}: {last_sync_time}")
    else:
        print(f"No previous sync found for customer {CUSTOMER_ID}. Doing full insert.")

    inserted = insert_only_sync(dr_coll, dc_coll, CUSTOMER_ID, last_sync_time)
    print(f"[{COLLECTION_NAME}] Insert-only sync complete for customer {CUSTOMER_ID}: inserted {inserted} docs.")

    dr_client.close()
    dc_client.close()

if __name__ == "__main__":
    main()

