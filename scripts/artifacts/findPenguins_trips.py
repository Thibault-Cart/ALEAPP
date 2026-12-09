__artifacts_v2__ = {
   
    "findPenguins_tripsList": {
        "name": "Find Penguins - Trips List",
        "description": "Reports the list of trips for the logged-in user.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-19",
        "requirements": "none",
        "category": "Find Penguins",
        "paths": (
            "*/data/data/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": "standard",
        "artifact_icon": "report",
    },
    "findPenguins_footprint": {
        "name": "Find Penguins - Footprint ",
        "description": "Reports footprint records joined to trips for the logged-in user.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-19",
        "requirements": "none",
        "category": "Find Penguins",
        "notes": "Reads the app database as stored. Missing columns in older database versions are left blank; numeric fields are not given meanings beyond their stored values.",
        "paths": (
            "*/data/data/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": "standard",
        "artifact_icon": "report",
    },
    "findPenguins_footprintComments": {
        "name": "Find Penguins -  Footprint Comments",
        "description": "Reports the list of comments and replies for the logged-in user's footprints.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-19",
        "requirements": "none",
        "category": "Find Penguins",
        "paths": (
            "*/data/data/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": "standard",
        "artifact_icon": "report",
    },
    "findPenguins_polyline": {
            "name": "Find Penguins - GPS tracks",
            "description": "Decodes route polylines associated with the logged-in user and exports each route as raw coordinates in a JSON file, the connected coordinates in a PNG image, and a KML file. KML files can be viewed with Google Earth. Note: A KML viewer that fetches online map data may disclose the route coordinates to the provider.",
            "author": "@Sofie",
            "creation_date": "2026-12-02",
            "last_update_date": "2026-12-03",
            "requirements": "polyline",
            "category": "Find Penguins",
            "notes": "A KML viewer that fetches online map data may disclose the route coordinates to the provider.",
            "paths": (
                "*/data/data/com.findpenguins.app/databases/fp-local-database*",
            ),
            "output_types": ["html", "tsv", "lava"],
            "artifact_icon": "report",
        },
    }


import html
import re
import polyline
import json

from scripts.ilapfuncs import (
    artifact_processor,
    get_file_path,
    get_sqlite_db_records,
    null_absent_columns,check_in_embedded_media,
)

from scripts.geo_utils import render_gps_track_png, build_track_kml




def get_country_codes(value):
    if value is None:
        return ""

    codes = []
    for flag in re.findall(r"[\U0001F1E6-\U0001F1FF]{2}", str(value)):
        code = "".join(chr(ord(character) - 0x1F1E6 + ord("A")) for character in flag)
        if code not in codes:
            codes.append(code)
    return ", ".join(codes)


def _weather_label(value):
    if value is None:
        return ""

    weather = str(value)
    weather_map = (
        ("🌬", "Wind"),
        ("🌧", "Rain"),
        ("🌙", "Night"),
        ("⛅", "Partly Cloudy"),
        ("☁️", "Cloudy"),
        ("☁", "Cloudy"),
        ("☀️", "Sunny"),
        ("☀", "Sunny"),
    )
    for emoji, label in weather_map:
        if emoji in weather:
            weather = weather.replace(emoji, label)

    weather = re.sub(r"\s*[-+]?\d+(?:[.,]\d+)?\s*(?:°C|C)?\s*$", "", weather)
    weather = re.sub(r"\s+", " ", weather).strip()
    return weather


def _weather_temperature(value):
    if value is None:
        return ""

    match = re.search(r"[-+]?\d.*$", str(value))
    return match.group(0).strip() if match else ""



# Field interpretation:
#   countries_list flag emojis are converted to their two-letter regional-indicator codes.
#   Distance is displayed together with its stored unit; privacy and count fields are unchanged.
#   Trips are selected by the user_id in user_logged_in_table.
@artifact_processor
def findPenguins_tripsList(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
       SELECT
    t.trip_id,
    t.user_id,
    t.name,
    t.description,
    t.description_default,
    t.start_date,
    t.end_date,
    t.privacy,
    t.stats_footprints AS nb_footprint,
    t.stats_countries AS nb_countries,
    t.stats_days AS nb_days,
    t.stats_distance AS distance_traveled,
    t.stats_distance_unit AS distance_unit,
    t.countries_list
FROM trips AS t
WHERE t.user_id = (
    SELECT user_id
    FROM user_logged_in_table
    LIMIT 1
)
ORDER BY t.sort_date DESC;
    """

    data_list = []
    db_records = get_sqlite_db_records(source_path, query)
    for record in db_records:
        countries = get_country_codes(record[13])
        data_list.append((
            record[0],
            record[1],
            record[2],
            record[3],
            record[4],
            record[5],
            record[6],
            record[7],
            record[8],
            record[9],
            record[10],
            f"{record[11]} {record[12]}",
            countries,
        ))

    data_headers = (
        "Trip ID",
        "User ID",
        "Name",
        "Description",
        "Description Default",
        "Start Date",
        "End Date",
        "Privacy",
        ("Number of Footprints", "number"),
        ("Number of Countries", "number"),
        ("Number of Days", "number"),
        "Distance Traveled",
        "Country Codes",
    )
    return data_headers, data_list, source_path


# Field interpretation:
#   Altitude keeps the substring from its first digit; any preceding sign or text is discarded.
#   Weather replaces known emoji and removes a trailing numeric/°C suffix.
#   Temperature keeps the substring from the first digit or sign through the end.
#   These weather and temperature mappings have not been verified against app data.
#   Footprints are selected through trips owned by the logged-in user.
@artifact_processor
def findPenguins_footprint(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
     SELECT
   
    t.trip_id,
    t.name AS trip_name,

    f.footprint_id,
    f.user_id,

    f.name AS footprint_name,
    f.text,

    f.dateLocal AS date_local,
    f.date_utc,
    f.day,

    f.place_name,
    f.country_code,

    f.lat,
    f.lng,
    f.altitude,

    f.privacy,

    f.weather,

    f.likes_count,
    f.comments_count

  
FROM footprints AS f

JOIN trips AS t
    ON t.trip_id = f.trip_id

WHERE t.user_id = (
    SELECT user_id
    FROM user_logged_in_table
    LIMIT 1
)

ORDER BY
    t.sort_date DESC,
    f.date_utc ASC;
    """

    data_list = []
    db_records = get_sqlite_db_records(
        source_path,
        null_absent_columns(source_path, query),
    )
    for record in db_records:
        row = list(record)
        altitude_match = re.search(r"\d.*$", str(row[13] or ""))
        row[13] = altitude_match.group(0).strip() if altitude_match else ""
        row.insert(16, _weather_temperature(row[15]))
        row[15] = _weather_label(row[15])
        data_list.append(tuple(row))

    data_headers = (
        "Trip ID",
        "Trip Name",
        "Footprint ID",
        "User ID",
        "Footprint Name",
        "Text",
        "Date Local",
        "Date UTC",
        "Day",
        "Place Name",
        "Country Code",
        "Latitude",
        "Longitude",
        "Altitude",
        "Privacy",
        "Weather",
        "Temperature",
        ("Likes Count", "number"),
        ("Comments Count", "number"),
    )
    return data_headers, data_list, source_path


# Field interpretation:
#   Comment Type is derived from parent_id: NULL is "comment", otherwise "reply".
#   insert_date is treated as Unix seconds. Rows are selected by footprint owner, not comment author.
@artifact_processor
def findPenguins_footprintComments(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
     SELECT
    f.footprint_id,
    f.name AS footprint_name,

    c.comment_id,
    c.parent_id,

    CASE
        WHEN c.parent_id IS NULL THEN 'comment'
        ELSE 'reply'
    END AS comment_type,

    c.user_id AS author_user_id,
    u.name AS author_name,

    c.text AS comment_text,

    datetime(c.insert_date, 'unixepoch') AS insert_date

FROM footprints AS f

JOIN comments AS c
    ON c.footprint_id = f.footprint_id

LEFT JOIN users AS u
    ON u.user_id = c.user_id

WHERE f.user_id = (
    SELECT user_id
    FROM user_logged_in_table
    LIMIT 1
)

ORDER BY
    f.footprint_id,
    COALESCE(c.parent_id, c.comment_id),
    CASE
        WHEN c.parent_id IS NULL THEN 0
        ELSE 1
    END,
    c.insert_date ASC;
    """

    data_list = []
    db_records = get_sqlite_db_records(source_path, query)
    for record in db_records:
        data_list.append((
            record[0],
            record[1],
            record[2],
            record[3],
            record[4],
            record[5],
            record[6],
            record[7],
            record[8],
        ))

    data_headers = (
        "Footprint ID",
        "Footprint Name",
        "Comment ID",
        "Parent ID",
        "Comment Type",
        "Author User ID",
        "Author Name",
        "Comment Text",
        ("Insert Date", "datetime")
    )
    return data_headers, data_list, source_path



# Field interpretation:
#   is_new=1 is labelled "not seen" and is_new=0 "seen"; other values are preserved.
#   updated_on values above 100000000000 are treated as milliseconds; smaller values as seconds.
#   This unit threshold is a parser heuristic, not verified against app data.
#   notifications.icon: stored notification type, reported as Type; values are not translated.
#   notifications.text: comment text is read after the final quote pair; other types keep
#   the final <font> value. The sender name is the first <b> value in notifications.text.
@artifact_processor
def findPenguins_notifications(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    # Use the real notifications table. Link fields identify the trip, footprint,
    # user or action associated with each news row.
    query = """
        SELECT
            n.newsId,
            n.icon,
            n.text,
            n.is_new,
            n.link_trip_id,
            n.link_trip_name,
            n.link_footprint_id,
            datetime(
                CASE
                    WHEN n.updated_on > 100000000000 THEN n.updated_on / 1000
                    ELSE n.updated_on
                END,
                'unixepoch'
            ) AS updated_on,
            logged.user_id,
            u.name AS logged_user_name
        FROM notifications AS n
        CROSS JOIN user_logged_in_table AS logged
        LEFT JOIN users AS u
            ON u.user_id = logged.user_id
        ORDER BY n.updated_on DESC;
    """

    data_list = []
    db_records = get_sqlite_db_records(
        source_path,
        null_absent_columns(source_path, query),
    )
    for record in db_records:
        notification_text = str(record[2] or "")

        sender_match = re.search(r"<b[^>]*>(.*?)</b>", notification_text, re.IGNORECASE | re.DOTALL)
        sender_name = html.unescape(sender_match.group(1)).strip() if sender_match else ""

        if record[1] == "comment":
            # Comment text is stored at the end, commonly between French quote marks.
            quoted_text = re.search(r"[«\"“](.*)[»\"”]\s*$", notification_text, re.DOTALL)
            if quoted_text:
                text = html.unescape(quoted_text.group(1)).strip()
            else:
                # Some comments have no quote marks; keep the text after the last colon.
                text = notification_text.rsplit(":", 1)[-1].strip()
                text = re.sub(r"</?[^>]+>", "", text)
                text = html.unescape(text).strip()
        else:
            # For other notification types, keep the text from the last <font> element.
            font_matches = re.findall(r"<font[^>]*>([^<]*)</font>", notification_text, re.IGNORECASE)
            text = font_matches[-1].strip() if font_matches else notification_text

        # is_new=1 means not seen; is_new=0 means seen.
        unread_state = "not seen" if record[3] == 1 else "seen" if record[3] == 0 else record[3]

        data_list.append((
            record[0],
            record[1],
            sender_name,
            text,
            unread_state,
            record[4],
            record[5],
            record[6],
            record[7],
           
        ))

    data_headers = (
        "News ID",
        "Type",
        "Sender Name",
        "Notification Text",
        "Unread",
        "Trip ID",
        "Trip Name",
        "Footprint ID",
        ("Updated On", "datetime"),
        
    )
    return data_headers, data_list, source_path


# Field interpretation:
#   The encoded polyline is decoded into latitude/longitude coordinates.
#   Transport Type and linked trip names/dates are reported as stored.
#   Routes are selected by logged-in user id in the route-user link or linked trip.
@artifact_processor
def findPenguins_polyline(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
        SELECT
    mrpt.polyline,
    mrpt.transport,
    GROUP_CONCAT(
        DISTINCT CASE
            WHEN mrjw.trip_id IS NOT NULL AND mrjw.trip_id != '' THEN trips.name
        END
    )AS trip_name,
    GROUP_CONCAT(
        DISTINCT CASE
            WHEN mrjw.trip_id IS NOT NULL AND mrjw.trip_id != '' THEN trips.start_date
        END
    ) AS start_date,
    GROUP_CONCAT(
        DISTINCT CASE
            WHEN mrjw.trip_id IS NOT NULL AND mrjw.trip_id != '' THEN trips.end_date
        END
    ) AS end_date
	
FROM map_route_path_table AS mrpt
JOIN map_route_join_with_trip_and_user_helper_table AS mrjw
    ON mrpt.id == mrjw.map_route_id
LEFT JOIN user_trips AS ut
    ON ut.trip_id = mrjw.trip_id
LEFT JOIN trips
    ON trips.trip_id = mrjw.trip_id
WHERE
    mrjw.user_id = (SELECT user_id FROM user_logged_in_table LIMIT 1)
    OR ut.user_id = (SELECT user_id FROM user_logged_in_table LIMIT 1)
GROUP BY mrpt.id;
    """

    data_list = []
    db_records = get_sqlite_db_records(source_path, query)
    for index, record in enumerate(db_records, start=1):
        encoded_polyline = record[0]
        transport_type = record[1]
        trip_name = record[2]
        start_date = record[3]
        end_date = record[4]
        if not encoded_polyline:
            continue
        coordinates = polyline.decode(encoded_polyline)
        coordinates_json = json.dumps([{"lat": lat, "lng": lng} for lat, lng in coordinates], ensure_ascii=False, indent=2).encode('utf-8')
        coordinates_reference_file = ''
        coordinates_reference_file = check_in_embedded_media(source_path, coordinates_json, f'route_{index}.json',
                                                            force_type='application/json',
                                                            force_extension='json') or ""
        
        picture_byte = render_gps_track_png(coordinates)
        picture_reference_file = ''
        picture_reference_file = (
            check_in_embedded_media(
                source_path,
                picture_byte,
                f"route_{index}.png",
                force_type="image/png",
                force_extension="png",
            )
            or ""
        )

        route_reference_file = ''
        kml_byte = build_track_kml(coordinates)
        if kml_byte:
            route_reference_file = check_in_embedded_media(source_path, kml_byte, f'route_{index}.kml',
                                                            force_type='application/vnd.google-earth.kml',
                                                            force_extension='kml') or ""
        data_list.append((
            transport_type, trip_name, start_date, end_date, picture_reference_file, route_reference_file, coordinates_reference_file))

    data_headers = (
        "Transport Type", "Trip Name", "Start Date", "End Date", ("Route Image", "media"), ("Route KML", "media"), ("Coordinates", "media"),
    )
    return data_headers, data_list, source_path


