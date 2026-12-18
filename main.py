import flask

import json
from icalendar import Calendar, Event, Alarm
from uuid import uuid4
import datetime
import os

def load_events(today: datetime.date) -> list:
    # Serve the current and the next year, as far as data is available. This covers
    # the transition at the turn of the year: once the calendar for the next year is
    # published, its JSON file can be added and is served right away alongside the
    # current year. Files for past years are ignored automatically.
    events = []
    for year in (today.year, today.year + 1):
        filename = f'aarau_entsorgung_{year}.json'
        if os.path.exists(filename):
            with open(filename, 'r') as file:
                events.extend(json.load(file))
    return events

def calendar(request: flask.Request) -> flask.Response:
    # We assume that the 'services' and 'regions' GET parameters exist. If they are missing,
    # the following lookups will error but this is OK.
    services = request.args.get('services').split(',')
    regions = request.args.get('regions').split(',')

    # Reminder parameters are options. If missing, None is returned. Otherwise,
    # the value is assumed to be an integer in minutes representing the offset
    # in minutes from midnight of the day of the event. Thus, positive offsets
    # are on the day of the event (makes sense for, e.g. 5 AM) and negative offsets
    # are on days prior to the event.
    reminder1 = request.args.get('reminder1')
    reminder2 = request.args.get('reminder2')

    data = load_events(datetime.date.today())
    c = Calendar()
    c.uid = uuid4()
    c.add('name', 'Entsorgungskalender Aarau')
    c.add('X-WR-CALNAME', 'Entsorgungskalender Aarau')
    c.add('prodid', '-//Entsorgungskalender Aarau//mweyland.github.io/entsorgung-aarau/')
    c.add('version', '2.0')

    for event in data:
        # Create event for services we subscribe to if they are not specific to a region (i.e. None)
        # or if they are for regions that we subscribe to.
        if event['service'] in services and (event['region'] is None or event['region'] in regions):
            # Details in parentheses: the region (only if several regions are subscribed)
            # and an optional note, e.g. 'Grüngut (Süd, Herbstlaub gratis)'.
            details = []
            if event['region'] in regions and len(regions) > 1:
                details.append(event['region'])
            if event.get('note'):
                details.append(event['note'])
            summary = event['service']
            if details:
                summary += f" ({', '.join(details)})"

            e = Event(summary = summary, uid=uuid4())
            e['dtstart;value=date'] = event['date']
            for r in reminder1, reminder2:
                if r is not None:
                    alarm = Alarm()
                    alarm.add('action', 'DISPLAY')
                    date = datetime.datetime.strptime(event['date'], '%Y%m%d')
                    alarm.add('description', f'{datetime.datetime.strftime(date, "%-d.%-m")}: {summary}')
                    alarm.add('trigger', datetime.timedelta(minutes=int(r)))
                    e.add_component(alarm)
            c.add_component(e)

    #last_modified = datetime.datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S GMT")
    headers = {
        'Content-Type': 'text/calendar; charset=UTF-8',
        'Content-Disposition': 'attachment; filename="entsorgung_aarau.ics"',
    }

    return flask.Response(c.to_ical(), 200, headers)
