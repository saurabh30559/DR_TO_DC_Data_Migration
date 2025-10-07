from pymongo import MongoClient
from datetime import datetime, timedelta
import random

# MongoDB connection (replace with your DR node URI)
MONGO_URI = "mongodb://10.27.4.143:27017/"
DB_NAME = "compliance_db"
COLLECTION_NAME = "compliance_report"

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
coll = db[COLLECTION_NAME]

# Sample values to randomize
report_names = [
    "Quarterly Compliance Check",
    "Internal Audit",
    "Vendor Risk Assessment",
    "Security Drill Report",
    "Post-Drill Compliance Review"
]
statuses = ["draft", "in-progress", "approved", "rejected"]
auditors = ["Alice", "Bob", "Charlie", "David", "Eve"]

def insert_dummy_docs(n=5, offset_days=0):
    """
    Insert n dummy documents with real-time timestamps.
    offset_days allows backdating or forward-dating docs.
    """
    docs = []
    for i in range(n):
        doc = {
            "report_name": random.choice(report_names),
            "status": random.choice(statuses),
            "Report_creation_Time": datetime.now() + timedelta(days=offset_days),
            "details": {
                "auditor": random.choice(auditors),
                "score": random.randint(70, 100)
            }
        }
        docs.append(doc)

    result = coll.insert_many(docs)
    print(f"Inserted {len(result.inserted_ids)} dummy documents into {COLLECTION_NAME}")

# Example: Insert 5 baseline docs
insert_dummy_docs(n=5, offset_days=-1)

# Example: Insert 3 "new" docs simulating DR drill activity
insert_dummy_docs(n=3, offset_days=0)

client.close()

