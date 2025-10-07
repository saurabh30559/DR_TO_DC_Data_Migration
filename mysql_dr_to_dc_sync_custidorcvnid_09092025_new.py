import mysql.connector
from datetime import datetime

# --- Configuration ---
dc_node = {
    "host": "10.17.4.191",
    "user": "root",
    "password": "2XMaaaKA"
}

dr_node = {
    "host": "10.17.4.173",
    "user": "druser",
    "password": "0AtGyK9G"
}

filter_customer = {
    "customer_id": 145067,
    "cust_id": 202,
    "cv_crm_id": "CVX-999"
}

SYSTEM_DBS = ('mysql', 'information_schema', 'performance_schema', 'sys')

# --- Helper functions ---
def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def get_databases(node, node_name="Node"):
    conn = mysql.connector.connect(host=node['host'], user=node['user'], password=node['password'])
    cursor = conn.cursor()
    cursor.execute("SHOW DATABASES")
    rows = cursor.fetchall()
    print(f"{timestamp()} Databases on {node_name}: {[row[0] for row in rows]}")
    dbs = [row[0] for row in rows if row[0] not in SYSTEM_DBS]
    cursor.close()
    conn.close()
    return dbs

def get_tables(config):
    conn = mysql.connector.connect(**config)
    cursor = conn.cursor()
    cursor.execute("SHOW TABLES")
    tables = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return tables

def get_columns(table, config):
    conn = mysql.connector.connect(**config)
    cursor = conn.cursor()
    cursor.execute(f"SHOW COLUMNS FROM {table}")
    cols = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return cols

def get_primary_keys(table, config, db_name):
    conn = mysql.connector.connect(**config)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COLUMN_NAME 
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND CONSTRAINT_NAME = 'PRIMARY'
    """, (db_name, table))
    pk_cols = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return pk_cols

def build_filter_clause(cols):
    conditions = []
    params = []
    for key, val in filter_customer.items():
        if key in cols and val is not None:
            conditions.append(f"{key} = %s")
            params.append(val)
    return conditions, params

# --- Fetch rows ---
def fetch_existing_dc_rows(table, dc_config):
    cols = get_columns(table, dc_config)
    non_auto_cols = [col for col in cols if col != "id"]
    if not non_auto_cols:
        return set(), cols
    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    cursor.execute(f"SELECT {', '.join(non_auto_cols)} FROM {table}")
    rows = set(cursor.fetchall())
    cursor.close()
    dc_conn.close()
    return rows, non_auto_cols

def fetch_dr_customer_rows(table, dr_config):
    cols = get_columns(table, dr_config)
    non_auto_cols = [col for col in cols if col != "id"]
    if not non_auto_cols:
        return [], cols

    conditions, params = build_filter_clause(cols)
    if not conditions:
        return [], cols

    where_clause = " OR ".join(conditions)
    dr_conn = mysql.connector.connect(**dr_config)
    cursor = dr_conn.cursor()
    cursor.execute(f"SELECT {', '.join(non_auto_cols)} FROM {table} WHERE {where_clause}", tuple(params))
    rows = cursor.fetchall()
    cursor.close()
    dr_conn.close()
    return rows, non_auto_cols

# --- Insert new rows ---
def insert_new_rows_dc(table, dc_config, new_rows, non_auto_cols):
    if not new_rows:
        print(f"{timestamp()} [{table}] No new rows to insert.")
        return 0

    placeholders = ", ".join(["%s"] * len(non_auto_cols))
    cols_str = ", ".join(non_auto_cols)

    inserted_count = 0
    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    try:
        for row in new_rows:
            cursor.execute(f"INSERT INTO {table} ({cols_str}) VALUES ({placeholders})", row)
            inserted_count += 1
        dc_conn.commit()
        print(f"{timestamp()} [{table}] Successfully inserted {inserted_count} new rows from DR.")
    except Exception as e:
        dc_conn.rollback()
        print(f"{timestamp()} [{table}] Failed to insert rows. Error: {e}")
    finally:
        cursor.close()
        dc_conn.close()
    return inserted_count

# --- Delete extra rows ---
def delete_extra_rows_dc(table, dc_config, db_name, rows_to_delete, non_auto_cols):
    if not rows_to_delete:
        print(f"{timestamp()} [{table}] No rows to delete.")
        return 0

    pk_cols = get_primary_keys(table, dc_config, db_name)
    if not pk_cols:
        print(f"{timestamp()} [{table}] Skipping delete — no primary key defined.")
        return 0

    deleted_count = 0
    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    try:
        for row in rows_to_delete:
            # Map column -> value
            row_dict = dict(zip(non_auto_cols, row))
            pk_values = [row_dict[pk] for pk in pk_cols if pk in row_dict]

            if len(pk_values) != len(pk_cols):
                continue  # skip if we don't have all PK values

            where_clause = " AND ".join([f"{pk} = %s" for pk in pk_cols])
            cursor.execute(f"DELETE FROM {table} WHERE {where_clause}", tuple(pk_values))
            deleted_count += 1

        dc_conn.commit()
        print(f"{timestamp()} [{table}] Successfully deleted {deleted_count} rows not found in DR.")
    except Exception as e:
        dc_conn.rollback()
        print(f"{timestamp()} [{table}] Failed to delete rows. Error: {e}")
    finally:
        cursor.close()
        dc_conn.close()
    return deleted_count

# --- Sync logic ---
def sync_database(db_name):
    print(f"\n{timestamp()} === Syncing database: {db_name} ===")
    dc_config = dc_node.copy()
    dr_config = dr_node.copy()
    dc_config['database'] = db_name
    dr_config['database'] = db_name

    tables = get_tables(dc_config)
    for table in tables:
        print(f"{timestamp()} -- Processing table: {table}")
        dc_rows, dc_cols = fetch_existing_dc_rows(table, dc_config)
        dr_rows, dr_cols = fetch_dr_customer_rows(table, dr_config)

        if not dc_cols or not dr_cols:
            print(f"{timestamp()} [{table}] Skipping — no relevant columns.")
            continue

        # Rows missing in DC → need insert
        new_rows = [r for r in dr_rows if r not in dc_rows]

        # Rows missing in DR → need delete
        rows_to_delete = [r for r in dc_rows if r not in set(dr_rows)]

        if new_rows:
            insert_new_rows_dc(table, dc_config, new_rows, dc_cols)
        else:
            print(f"{timestamp()} [{table}] No new rows to insert from DR.")

        if rows_to_delete:
            delete_extra_rows_dc(table, dc_config, db_name, rows_to_delete, dc_cols)
        else:
            print(f"{timestamp()} [{table}] No rows to delete from DC.")

# --- Main ---
if __name__ == "__main__":
    # Print databases on both DC and DR
    dc_dbs = get_databases(dc_node, "DC (Master)")
    dr_dbs = get_databases(dr_node, "DR (Slave)")

    # Use DC databases for syncing (assumes DC has all DBs)
    for db in dc_dbs:
        sync_database(db)

