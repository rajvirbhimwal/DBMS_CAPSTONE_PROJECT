import os
from datetime import datetime, timezone
from pymongo import MongoClient, ASCENDING
from dotenv import load_dotenv

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
mongo_db = client[os.getenv("MONGO_DB", "student_ai_analytics")]

ai_profiles_col = mongo_db["student_ai_profiles"]
activity_logs_col = mongo_db["learning_activity_logs"]

# Ensure Indexes (including TTL index for auto-expiring old clickstream logs after 365 days)
ai_profiles_col.create_index([("student_id", ASCENDING)], unique=True)
activity_logs_col.create_index([("student_id", ASCENDING)])
activity_logs_col.create_index([("timestamp", ASCENDING)], expireAfterSeconds=31536000)

def get_student_mongo_data(student_id: int):
    profile = ai_profiles_col.find_one({"student_id": student_id}, {"_id": 0})
    logs = list(
        activity_logs_col.find({"student_id": student_id}, {"_id": 0})
        .sort("timestamp", -1)
        .limit(10)
    )
    return {
        "ai_profile": profile,
        "recent_activity_logs": logs
    }

def upsert_ai_profile(student_id: int, profile_data: dict):
    profile_data["student_id"] = student_id
    profile_data["last_updated"] = datetime.now(timezone.utc).isoformat()
    ai_profiles_col.update_one(
        {"student_id": student_id},
        {"$set": profile_data},
        upsert=True
    )
    return ai_profiles_col.find_one({"student_id": student_id}, {"_id": 0})

def log_learning_activity(student_id: int, event_type: str, metadata: dict):
    doc = {
        "student_id": student_id,
        "event_type": event_type,
        "metadata": metadata,
        "timestamp": datetime.now(timezone.utc)
    }
    activity_logs_col.insert_one(doc)

def get_batch_weak_topics_aggregation():
    """MongoDB Aggregation Pipeline: Finds most common weak topics across all students."""
    pipeline = [
        {"$unwind": "$weak_courses"},
        {"$group": {
            "_id": "$weak_courses.course_code",
            "course_name": {"$first": "$weak_courses.course_name"},
            "struggling_students_count": {"$sum": 1},
            "avg_score_in_weak_group": {"$avg": "$weak_courses.score"}
        }},
        {"$sort": {"struggling_students_count": -1}},
        {"$limit": 5}
    ]
    return list(ai_profiles_col.aggregate(pipeline))