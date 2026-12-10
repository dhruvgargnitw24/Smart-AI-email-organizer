import json
from typing import List

from backend.app.models.email import Email
from backend.app.models.event import Event
from backend.app.models.task import Task

COMMON_SYSTEM_PROMPT = """You are an email information-extraction assistant.
Analyze the incoming email (and any prior messages/tasks/events from the SAME email thread) and return ONLY valid JSON matching this schema:
{
  "tasks": [
    {
      "action": "create" | "update" | "cancel" | "confirm",
      "target_task_id": integer or null,
      "title": string,
      "description": string or null,
      "deadline": ISO-8601 datetime string (e.g. "2026-12-10T17:00:00Z") or null,
      "priority": "high" | "medium" | "low"
    }
  ],
  "events": [
    {
      "action": "create" | "update" | "cancel" | "postpone" | "confirm",
      "target_event_id": integer or null,
      "title": string,
      "start_time": ISO-8601 datetime string or null,
      "end_time": ISO-8601 datetime string or null,
      "location": string or null,
      "meeting_link": string or null,
      "postponed_without_new_date": boolean
    }
  ]
}

Strict rules:
1. Distinguish tasks (action items, deliverables, implicit actions like confirming attendance or sending a document) from events (meetings, interviews, scheduled calls, webinars).
2. Extract ALL actionable tasks from an email (multiple tasks allowed).
3. NEVER invent missing dates, times, locations, or meeting links. Use null when missing or ambiguous.
4. Thread-aware updates: ONLY use target_task_id or target_event_id from the provided "Existing Thread Tasks" or "Existing Thread Events" lists when the email updates, reschedules, postpones, cancels, or confirms an existing item. Otherwise use action="create" and target_*_id=null.
5. If an event is postponed WITHOUT a new confirmed date/time, set action="postpone", postponed_without_new_date=true, start_time=null, end_time=null.
6. Return ONLY raw JSON, no markdown or commentary."""


def format_thread_context(
    email: Email,
    thread_messages: List[Email],
    thread_tasks: List[Task],
    thread_events: List[Event],
) -> str:
    """Build a single unified prompt payload for all email categories."""
    prior_msgs_block = [
        f"- [{msg.received_at.isoformat()}] From: {msg.sender} | Subject: {msg.subject}\n"
        f"  Body: {msg.body[:1000]}"
        for msg in thread_messages[-5:]
    ]

    tasks_block = [
        {
            "task_id": t.task_id,
            "title": t.title,
            "deadline": t.deadline.isoformat() if t.deadline else None,
            "priority": t.priority,
            "status": t.status,
            "review_status": t.review_status,
        }
        for t in thread_tasks
    ]
    events_block = [
        {
            "event_id": ev.event_id,
            "title": ev.title,
            "start_time": ev.start_time.isoformat() if ev.start_time else None,
            "end_time": ev.end_time.isoformat() if ev.end_time else None,
            "location": ev.location,
            "meeting_link": ev.meeting_link,
            "status": ev.status,
            "review_status": ev.review_status,
        }
        for ev in thread_events
    ]

    return (
        f"Thread ID: {email.thread_id}\n\n"
        f"Prior Messages in Same Thread:\n"
        f"{chr(10).join(prior_msgs_block) if prior_msgs_block else '(None)'}\n\n"
        f"Existing Thread Tasks:\n{json.dumps(tasks_block, indent=2)}\n\n"
        f"Existing Thread Events:\n{json.dumps(events_block, indent=2)}\n\n"
        f"Current Email to Analyze:\n"
        f"Received At: {email.received_at.isoformat()}\n"
        f"From: {email.sender}\n"
        f"Subject: {email.subject}\n"
        f"Body:\n{email.body}"
    )
