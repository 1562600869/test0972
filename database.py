import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'dive_club.db')

CERT_LEVELS = ['OW', 'AOW', 'Rescue', 'Divemaster', 'Instructor']
AGENCIES = ['PADI', 'SSI', 'NAUI', '其他']


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nickname TEXT NOT NULL,
            phone TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            cert_level TEXT NOT NULL,
            agency TEXT NOT NULL,
            issue_date TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (member_id) REFERENCES members (id)
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS dive_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            dive_date TEXT NOT NULL,
            site_name TEXT NOT NULL,
            max_depth REAL NOT NULL,
            duration INTEGER NOT NULL,
            visibility REAL,
            water_temp REAL,
            buddy_name TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (member_id) REFERENCES members (id)
        )
    ''')

    conn.commit()
    conn.close()


def get_member_highest_cert(member_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT cert_level FROM certificates
        WHERE member_id = ?
        ORDER BY id DESC
        LIMIT 1
    ''', (member_id,))
    row = c.fetchone()
    conn.close()
    return row['cert_level'] if row else None


def add_member(nickname, phone):
    conn = get_connection()
    c = conn.cursor()
    c.execute('INSERT INTO members (nickname, phone) VALUES (?, ?)', (nickname, phone))
    conn.commit()
    member_id = c.lastrowid
    conn.close()
    return member_id


def get_all_members():
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM members ORDER BY id DESC')
    rows = c.fetchall()
    members = []
    for row in rows:
        member = dict(row)
        member['highest_cert'] = get_member_highest_cert(row['id'])
        members.append(member)
    conn.close()
    return members


def get_member(member_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM members WHERE id = ?', (member_id,))
    row = c.fetchone()
    if row:
        member = dict(row)
        member['highest_cert'] = get_member_highest_cert(member_id)
        conn.close()
        return member
    conn.close()
    return None


def update_member(member_id, nickname, phone):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE members SET nickname = ?, phone = ? WHERE id = ?',
              (nickname, phone, member_id))
    conn.commit()
    updated = c.rowcount > 0
    conn.close()
    return updated


def delete_member(member_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM certificates WHERE member_id = ?', (member_id,))
    c.execute('DELETE FROM dive_logs WHERE member_id = ?', (member_id,))
    c.execute('DELETE FROM members WHERE id = ?', (member_id,))
    conn.commit()
    deleted = c.rowcount > 0
    conn.close()
    return deleted


def add_certificate(member_id, cert_level, agency, issue_date):
    if cert_level not in CERT_LEVELS:
        raise ValueError(f'无效的证书等级: {cert_level}，允许值: {", ".join(CERT_LEVELS)}')
    if agency not in AGENCIES:
        raise ValueError(f'无效的颁发机构: {agency}，允许值: {", ".join(AGENCIES)}')
    highest = get_member_highest_cert(member_id)
    if highest:
        new_idx = CERT_LEVELS.index(cert_level)
        current_idx = CERT_LEVELS.index(highest)
        if new_idx < current_idx:
            raise ValueError(
                f'新证书等级 {cert_level} 低于当前最高等级 {highest}，不允许降级记录'
            )
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO certificates (member_id, cert_level, agency, issue_date)
        VALUES (?, ?, ?, ?)
    ''', (member_id, cert_level, agency, issue_date))
    conn.commit()
    cert_id = c.lastrowid
    conn.close()
    return cert_id


def get_member_certificates(member_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT c.*, m.nickname as member_name
        FROM certificates c
        JOIN members m ON c.member_id = m.id
        WHERE c.member_id = ?
        ORDER BY c.issue_date DESC
    ''', (member_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_all_certificates():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT c.*, m.nickname as member_name
        FROM certificates c
        JOIN members m ON c.member_id = m.id
        ORDER BY c.issue_date DESC
    ''')
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def delete_certificate(cert_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM certificates WHERE id = ?', (cert_id,))
    conn.commit()
    deleted = c.rowcount > 0
    conn.close()
    return deleted


def add_dive_log(member_id, dive_date, site_name, max_depth, duration,
                 visibility=None, water_temp=None, buddy_name=None, notes=None):
    if not isinstance(max_depth, (int, float)) or max_depth != int(max_depth):
        raise ValueError('最大深度必须为整数')
    max_depth = int(max_depth)
    if max_depth < 1 or max_depth > 350:
        raise ValueError('最大深度必须在1到350米之间')
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO dive_logs (member_id, dive_date, site_name, max_depth, duration,
                               visibility, water_temp, buddy_name, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (member_id, dive_date, site_name, max_depth, duration,
          visibility, water_temp, buddy_name, notes))
    conn.commit()
    log_id = c.lastrowid
    conn.close()
    return log_id


def get_member_dive_logs(member_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT d.*, m.nickname as member_name
        FROM dive_logs d
        JOIN members m ON d.member_id = m.id
        WHERE d.member_id = ?
        ORDER BY d.dive_date DESC, d.id DESC
    ''', (member_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_all_dive_logs():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT d.*, m.nickname as member_name
        FROM dive_logs d
        JOIN members m ON d.member_id = m.id
        ORDER BY d.dive_date DESC, d.id DESC
    ''')
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def delete_dive_log(log_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM dive_logs WHERE id = ?', (log_id,))
    conn.commit()
    deleted = c.rowcount > 0
    conn.close()
    return deleted


def get_member_stats(member_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT
            COUNT(*) as total_dives,
            COALESCE(SUM(duration), 0) as total_duration,
            COALESCE(MAX(max_depth), 0) as max_depth
        FROM dive_logs
        WHERE member_id = ?
    ''', (member_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else {'total_dives': 0, 'total_duration': 0, 'max_depth': 0}


def get_monthly_top5():
    now = datetime.now()
    month_start = now.strftime('%Y-%m-01')
    next_month = (now.month % 12) + 1
    year = now.year if next_month > 1 else now.year + 1
    month_end = f'{year:04d}-{next_month:02d}-01'

    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT
            m.id as member_id,
            m.nickname,
            COUNT(d.id) as dive_count
        FROM members m
        LEFT JOIN dive_logs d ON m.id = d.member_id
            AND d.dive_date >= ? AND d.dive_date < ?
        GROUP BY m.id, m.nickname
        ORDER BY dive_count DESC, m.id ASC
        LIMIT 5
    ''', (month_start, month_end))
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]
