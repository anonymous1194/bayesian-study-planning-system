"""
Calendar layer. The planner talks only to CalendarBackend, so it runs on:
  * MockCalendar          - in-memory, offline; exports a real .ics file
  * GoogleCalendarBackend - Google Calendar API v3 (OAuth credentials.json), same interface
"""
import datetime as dt
import os
import uuid
from zoneinfo import ZoneInfo

TAG = "[StudyPlanner]"          # events the planner owns; user's own events are never modified
DAY_START, DAY_END = 8, 22      # hours the planner may schedule in
MIN_CHUNK = dt.timedelta(minutes=45)   # do not split a study block into pieces shorter than this


class CalendarBackend:
    def list_events(self, day): raise NotImplementedError
    def create_event(self, title, start, end, description="", all_day=False): raise NotImplementedError
    def delete_event(self, event_id): raise NotImplementedError


def _ics_escape(text):
    """RFC 5545 TEXT escaping (backslash, semicolon, comma, newline)."""
    return (str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


class MockCalendar(CalendarBackend):
    def __init__(self):
        self.events = {}

    def list_events(self, day):
        return [e for e in self.events.values() if e["start"].date() == day]

    def create_event(self, title, start, end, description="", all_day=False):
        eid = uuid.uuid4().hex[:8]
        self.events[eid] = dict(id=eid, title=title, start=start, end=end,
                                description=description, all_day=all_day)
        return eid

    def delete_event(self, event_id):
        self.events.pop(event_id, None)

    def export_ics(self, path):
        f = lambda d: d.strftime("%Y%m%dT%H%M%S")
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BayesStudyPlanner//EN", "CALSCALE:GREGORIAN"]
        for e in sorted(self.events.values(), key=lambda x: (x["start"], x["title"])):
            lines += ["BEGIN:VEVENT", f"UID:{e['id']}@studyplanner", f"DTSTAMP:{stamp}"]
            if e["all_day"]:
                lines += [f"DTSTART;VALUE=DATE:{e['start']:%Y%m%d}",
                          f"DTEND;VALUE=DATE:{(e['start'] + dt.timedelta(days=1)):%Y%m%d}"]
            else:
                lines += [f"DTSTART:{f(e['start'])}", f"DTEND:{f(e['end'])}"]
            lines += [f"SUMMARY:{_ics_escape(e['title'])}", f"DESCRIPTION:{_ics_escape(e['description'])}",
                      "END:VEVENT"]
        lines.append("END:VCALENDAR")
        with open(path, "w", newline="") as fh:
            fh.write("\r\n".join(lines) + "\r\n")


class GoogleCalendarBackend(CalendarBackend):
    """Google Calendar API v3.  pip install google-api-python-client google-auth-oauthlib
    Put your OAuth client file at credentials.json (Calendar API enabled in Google Cloud Console, see README).
    The first run opens a browser for consent and caches the login in token.json.
    `service` can be injected (used by tests with a fake client)."""
    SCOPES = ["https://www.googleapis.com/auth/calendar"]

    def __init__(self, calendar_id="primary", tz="America/Vancouver", service=None,
                 credentials_file="credentials.json", token_file="token.json"):
        self.cal, self.tz = calendar_id, ZoneInfo(tz)
        if service is None:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
            creds = None
            if os.path.exists(token_file):
                creds = Credentials.from_authorized_user_file(token_file, self.SCOPES)
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    creds = InstalledAppFlow.from_client_secrets_file(credentials_file, self.SCOPES) \
                        .run_local_server(port=0)
                with open(token_file, "w") as fh:
                    fh.write(creds.to_json())
            service = build("calendar", "v3", credentials=creds)
        self.svc = service

    def list_events(self, day):
        t0 = dt.datetime.combine(day, dt.time.min, tzinfo=self.tz)
        t1 = t0 + dt.timedelta(days=1)
        items = self.svc.events().list(calendarId=self.cal, timeMin=t0.isoformat(), timeMax=t1.isoformat(),
                                       singleEvents=True, orderBy="startTime").execute().get("items", [])
        out = []
        for i in items:
            s, e = i["start"].get("dateTime"), i["end"].get("dateTime")
            if s and e:      # timed events only; all-day items are not "busy time" for scheduling
                conv = lambda x: dt.datetime.fromisoformat(x).astimezone(self.tz).replace(tzinfo=None)
                out.append(dict(id=i["id"], title=i.get("summary", ""), start=conv(s), end=conv(e), all_day=False))
            else:
                d = dt.date.fromisoformat(i["start"]["date"])
                out.append(dict(id=i["id"], title=i.get("summary", ""),
                                start=dt.datetime.combine(d, dt.time.min), end=dt.datetime.combine(d, dt.time.min),
                                all_day=True))
        return out

    def create_event(self, title, start, end, description="", all_day=False):
        body = {"summary": title, "description": description}
        if all_day:
            body["start"] = {"date": start.date().isoformat()}
            body["end"] = {"date": (start.date() + dt.timedelta(days=1)).isoformat()}
        else:
            body["start"] = {"dateTime": start.replace(tzinfo=self.tz).isoformat(), "timeZone": str(self.tz)}
            body["end"] = {"dateTime": end.replace(tzinfo=self.tz).isoformat(), "timeZone": str(self.tz)}
        return self.svc.events().insert(calendarId=self.cal, body=body).execute()["id"]

    def delete_event(self, event_id):
        self.svc.events().delete(calendarId=self.cal, eventId=event_id).execute()


def free_windows(cal, day):
    """Free (start, end) gaps between DAY_START and DAY_END around ALL timed events (incl. planner's own)."""
    busy = sorted((e["start"], e["end"]) for e in cal.list_events(day) if not e.get("all_day"))
    cur = dt.datetime.combine(day, dt.time(DAY_START))
    end = dt.datetime.combine(day, dt.time(DAY_END))
    gaps = []
    for s, e in busy:
        if s > cur:
            gaps.append((cur, min(s, end)))
        cur = max(cur, e)
    if cur < end:
        gaps.append((cur, end))
    return [(a, b) for a, b in gaps if b > a]


def free_hours(cal, day):
    return sum((b - a).total_seconds() for a, b in free_windows(cal, day)) / 3600


def clear_planner_events(cal, day):
    """Delete only events the planner created (title starts with TAG) on this day."""
    for e in cal.list_events(day):
        if e["title"].startswith(TAG):
            cal.delete_event(e["id"])


def schedule_block(cal, day, hours, title, description=""):
    """Place `hours` of study into free gaps (chunks >= 45 min, except a final smaller remainder).
    Returns [(start, end)] actually placed; the caller compares with `hours` to detect a shortfall."""
    need, placed = dt.timedelta(hours=hours), []
    for s, e in free_windows(cal, day):
        if need <= dt.timedelta(0):
            break
        chunk = min(e - s, need)
        if chunk < min(MIN_CHUNK, need):          # gap too small to be a useful session
            continue
        cal.create_event(title, s, s + chunk, description)
        placed.append((s, s + chunk)); need -= chunk
    return placed


def create_rest_day(cal, day):
    t = dt.datetime.combine(day, dt.time(0))
    cal.create_event(f"{TAG} Rest day - no studying", t, t, "Planner chose recovery today.", all_day=True)
