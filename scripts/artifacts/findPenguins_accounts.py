__artifacts_v2__ = {
    "findPenguins_accountInfo": {
        "name": "Find Penguins - Account Information",
        "description": "Reports the account information of the logged-in user and the cached "
                       "profile image when found.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-24",
        "requirements": "none",
        "category": "Find Penguins",
        "notes": "The Profile Image is matched from user_image_sizes_m_s_url by its lowercase "
                 "SHA-256 (UTF-8) filename plus .0 in image_manager_disk_cache. Both the "
                 "user_image_sizes_m_s_url and user_image_sizes_l_url hashes matched cache "
                 "files in the supplied extraction; this artifact displays the m_s image only. "
                 "If no matching m_s cache file exists, the account row remains and the image "
                 "is blank.",
        "paths": (
            "*/data/data/com.findpenguins.app/databases/fp-local-database*",
            "*/data/data/com.findpenguins.app/cache/image_manager_disk_cache/*.0",
        ),
        "output_types": "standard",
        "artifact_icon": "user",
    },
    "findPenguins_followers": {
        "name": "Find Penguins - Follower ",
        "description": "Reports user records that are following the logged-in user.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-19",
        "requirements": "none",
        "category": "Find Penguins",
        "notes": "Following State and Follower State are reported as stored; their numeric meanings "
                 "have not been verified. In the supplied query output, Email and Follow Request "
                 "Count were blank for all four rows; other extractions have not been checked.",
        "paths": (
            "*/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": ["html", "tsv", "lava"],
        "artifact_icon": "user",
    },
    "findPenguins_following": {
        "name": "Find Penguins - Account followed",
        "description": "Reports user records that are followed by the logged-in user.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-19",
        "requirements": "none",
        "category": "Find Penguins",
        "notes": "Following State and Follower State are reported as stored; their numeric meanings have not been verified. In the supplied query output, Email and Follow Request Count were blank for all four rows; other extractions have not been checked.",
        "paths": (
            "*/data/data/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": ["html", "tsv", "lava"],
        "artifact_icon": "user",
    },
    "findPenguins_notifications": {
        "name": "Find Penguins - Notifications",
        "description": "Reports Find Penguins notifications and linked activity.",
        "author": "@ThibaultCart",
        "creation_date": "2026-12-02",
        "last_update_date": "2026-12-02",
        "requirements": "none",
        "category": "Find Penguins",
        "notes": "Updated On millisecond values are converted to Unix seconds. Unread=1 is reported as not seen and 0 as seen; other stored values remain unchanged. Image fields are not reported.",
        "paths": (
            "*/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": "standard",
        "artifact_icon": "user",
    },
    "findPenguins_privateMessage": {
        "name": "Find Penguins - Private Messages",
        "description": "Reports the list of private messages for the logged-in user.",
        "author": "@ThibaultCart",
        "creation_date": "2026-11-19",
        "last_update_date": "2026-11-19",
        "requirements": "none",
        "category": "Find Penguins",
        "paths": (
            "*/data/data/com.findpenguins.app/databases/fp-local-database*",
        ),
        "output_types": "standard",
        "artifact_icon": "user",
    },
}

import hashlib
import html
import re

from scripts.artifacts.storagePathViews import canonical_path, unique_files
from scripts.filetype import guess_extension, guess_mime
from scripts.ilapfuncs import (
    artifact_processor,
    check_in_media,
    get_file_path,
    get_sqlite_db_records,
    logfunc,
    null_absent_columns,
)


def _path_basename(path):
    return str(path).replace("\\", "/").rsplit("/", 1)[-1]


def _container_key(context, path):
    relative_path = str(context.get_relative_path(path)).replace("\\", "/")
    path_parts = relative_path.split("/")
    try:
        package_index = path_parts.index("com.findpenguins.app")
    except ValueError:
        return None
    app_directory = "/".join(path_parts[:package_index + 1])
    return canonical_path(app_directory)[0]





def get_country_codes(value):
    if value is None:
        return ""

    codes = []
    for flag in re.findall(r"[\U0001F1E6-\U0001F1FF]{2}", str(value)):
        code = "".join(chr(ord(character) - 0x1F1E6 + ord("A")) for character in flag)
        if code not in codes:
            codes.append(code)
    return ", ".join(codes)




# Field interpretation:
#   The account row is selected by user_logged_in_table.
#   Profile Image is matched by hashing the stored m_s URL and looking for its .0 cache file.
#   The URL-to-cache filename mapping has not been validated against real data.
@artifact_processor
def findPenguins_accountInfo(context):
    files_found = [str(path) for path in unique_files(context)]
    database_paths = [
        path for path in files_found
        if _path_basename(path) == "fp-local-database"
    ]
    cache_index = {}
    for path in files_found:
        if not _path_basename(path).endswith(".0"):
            continue
        container = _container_key(context, path)
        if container is not None:
            cache_index.setdefault((container, _path_basename(path)), []).append(path)

    query = """
        SELECT u.user_id,u.name,u.profile_url,u.homebase,u.bio,u.tagline,u.website,
               u.followers_total,u.following_total,u.user_image_sizes_m_s_url
        FROM users u
        WHERE u.user_id=(SELECT user_id FROM user_logged_in_table LIMIT 1);
    """

    data_list = []
    source_paths = set()
    for source_path in database_paths:
        source_paths.add(source_path)
        container = _container_key(context, source_path)
        db_records = get_sqlite_db_records(
            source_path,
            null_absent_columns(source_path, query),
        )
        for record in db_records:
            profile_image = ""
            image_url = record[9]
            if container is not None and isinstance(image_url, str) and image_url:
                cache_name = hashlib.sha256(image_url.encode("utf-8")).hexdigest() + ".0"
                candidates = cache_index.get((container, cache_name), [])
                if len(candidates) == 1:
                    cache_path = candidates[0]
                    mime_type = guess_mime(cache_path)
                    extension = guess_extension(cache_path)
                    media_name = f"Profile Image.{extension}" if extension else "Profile Image"
                    profile_image = check_in_media(
                        cache_path,
                        name=media_name,
                        force_type=mime_type,
                        force_extension=extension,
                    ) or ""
                    source_paths.add(cache_path)
                elif len(candidates) > 1:
                    logfunc(
                        f"Find Penguins profile image cache match is ambiguous for "
                        f"{context.get_relative_path(source_path)}: {cache_name}"
                    )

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
                profile_image,
            ))

    data_headers = (
        "User ID",
        "Name",
        "Profile URL",
        "Homebase",
        "Bio",
        "Tagline",
        "Website",
        "Followers Total",
        "Following Total",
        ("Profile Image", "media"),
    )
    return data_headers, data_list, "\n".join(sorted(source_paths))


# Field interpretation:
#   The parser maps following_state 1 to "followback" and 3 to "blocked".
#   These meanings are not verified; other values are preserved as stored.
#   The query also filters on follower_state=1.
@artifact_processor
def findPenguins_followers(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
        SELECT user_id, name, email, profile_url, following_state,
               followers_total, following_total
        FROM users
        WHERE follower_state = 1
        ORDER BY name;
    """

    data_list = []
    db_records = get_sqlite_db_records(source_path, query)
    for record in db_records:
        following_state = record[4]
        if following_state == 1:
            following_state = "followback"
        elif following_state == 3:
            following_state = "blocked"
        data_list.append((
            record[0],
            record[1],
            record[2],
            record[3],
            following_state,
            record[5],
            record[6],
        ))

    data_headers = (
        "User ID",
        "Name",
        "Email",
        "Profile URL",
        "Following State",
        ("Followers Total", "number"),
        ("Following Total", "number"),
        
    )
    return data_headers, data_list, source_path


# Field interpretation:
#   The parser maps follower_state 1 to "followback"; this meaning is not verified.
#   Other values are preserved as stored.
#   The query selects entries whose list_type is "following" and whose owner is logged in.
@artifact_processor
def findPenguins_following(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
        SELECT
    u.user_id,
    u.name,
    u.follower_state,
    u.followers_total,
    u.following_total
FROM follow_list_entries AS fle
JOIN users AS u
    ON u.user_id = fle.user_id
WHERE fle.list_owner_id = (
    SELECT user_id
    FROM user_logged_in_table
    LIMIT 1
)
AND fle.list_type = 'following'
ORDER BY u.name;
    """

    data_list = []
    db_records = get_sqlite_db_records(source_path, query)
    for record in db_records:
        follower_state = "followback" if record[2] == 1 else record[2]
        data_list.append((
            record[0],
            record[1],
            follower_state,
            record[3],
            record[4],
        ))

    data_headers = (
        "User ID",
        "Name",
        "Follower State",
        ("Followers Total", "number"),
        ("Following Total", "number"),
    )
    return data_headers, data_list, source_path






# Field interpretation:
#   notifications.is_new: 1 = not seen, 0 = seen.
#   notifications.updated_on: millisecond Unix time is divided by 1000 before UTC conversion.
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
#   direct_messages.unread: 1 = not seen, 0 = seen.
#   direct_messages.status: 1 = ok, 3 = message not arrived.
#   Other values are reported as stored; their meanings are not established.
@artifact_processor
def findPenguins_privateMessage(context):
    files_found = context.get_files_found()
    source_path = get_file_path(files_found, "fp-local-database")

    query = """
     SELECT
    dm.id_api AS message_id,
    dm.chat_id,
    chat_user.name AS chat_with_name,

    dm.sender_user_id,
    sender.name AS sender_name,

    dm.text AS message,
    dm.timestamp,
    dm.unread,
    dm.status

FROM direct_messages AS dm

LEFT JOIN users AS sender
    ON sender.user_id = dm.sender_user_id

LEFT JOIN users AS chat_user
    ON chat_user.user_id = dm.chat_id

ORDER BY
    
    dm.timestamp ASC,dm.chat_id ASC;
    """

    data_list = []
    db_records = get_sqlite_db_records(source_path, query)
    for record in db_records:
        unread_state = "unread" if record[7] == 1 else "read" if record[7] == 0 else record[7]
        message_status = "message delivered" if record[8] == 1 else "message not delivered" if record[8] == 3 else record[8]
        data_list.append((
            record[0],
            record[1],
            record[2],
            record[3],
            record[4],
            record[5],
            record[6],
            unread_state,
            message_status,
        ))

    data_headers = (
        "Message ID",
        "Chat ID",
        "Chat With Name",
        "Sender User ID",
        "Sender Name",
        "Message",
        ("Timestamp", "datetime"),
        "Read State",
        "Status",
    )
    return data_headers, data_list, source_path

# Field interpretation:
#   notifications.is_new: 1 = not seen, 0 = seen.
#   notifications.updated_on: millisecond Unix time is divided by 1000 before UTC conversion.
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
        "Read state",
        "Trip ID",
        "Trip Name",
        "Footprint ID",
        ("Updated On", "datetime"),
        
    )
    return data_headers, data_list, source_path
