import mysql.connector

dc_node = {
    "host": "10.17.4.191",
    "user": "root",
    "password": "2XMaaaKA"
}

dr_node = {
    "host": "10.17.4.173",
    "user": "root",
    "password": "0AtGyK9G"
}

filter_customer = {
    "customer_id": 145067,
    "cv_crm_id": None
}

SYSTEM_DBS = ('mysql', 'information_schema', 'performance_schema', 'sys')

def get_databases(node):
    """Fetch all non-system databases from the node."""
    conn = mysql.connector.connect(host=node['host'], user=node['user'], password=node['password'])
    cursor = conn.cursor()
    cursor.execute("SHOW DATABASES")
    dbs = [row[0] for row in cursor.fetchall() if row[0] not in SYSTEM_DBS]
    cursor.close()
    conn.close()
    return dbs


def filter_databases_by_customer(all_dbs):
    """Only keep databases where the customer exists in at least one table."""
    customer_dbs = []
    for db in all_dbs:
        dr_config_db = dr_node.copy()
        dr_config_db['database'] = db
        try:
            conn = mysql.connector.connect(**dr_config_db)
            cursor = conn.cursor()
            cursor.execute("SHOW TABLES")
            tables = [row[0] for row in cursor.fetchall()]

            found = False
            for table in tables:
                cursor.execute(f"SHOW COLUMNS FROM {table}")
                cols = [row[0] for row in cursor.fetchall()]
                filter_col = None
                value = None
                if 'customer_id' in cols and filter_customer.get('customer_id') is not None:
                    filter_col = 'customer_id'
                    value = filter_customer['customer_id']
                elif 'cv_crm_id' in cols and filter_customer.get('cv_crm_id') is not None:
                    filter_col = 'cv_crm_id'
                    value = filter_customer['cv_crm_id']

                if filter_col:
                    cursor.execute(f"SELECT 1 FROM {table} WHERE {filter_col} = %s LIMIT 1", (value,))
                    if cursor.fetchone():
                        found = True
                        break  # database contains the customer

            if found:
                customer_dbs.append(db)
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"!! Error accessing database {db}: {e}")
    return customer_dbs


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
    cols = cursor.fetchall()
    cursor.close()
    conn.close()
    return [col[0] for col in cols]


def fetch_dc_records(table, dc_config):
    """Fetch records from DC by customer filter (only IDs)."""
    cols = get_columns(table, dc_config)
    filters = []
    params = []
    if 'customer_id' in cols and filter_customer.get('customer_id') is not None:
        filters.append("customer_id = %s")
        params.append(filter_customer['customer_id'])
    if 'cv_crm_id' in cols and filter_customer.get('cv_crm_id') is not None:
        filters.append("cv_crm_id = %s")
        params.append(filter_customer['cv_crm_id'])

    if not filters:
        return set()

    where_clause = " AND ".join(filters)
    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    cursor.execute(f"SELECT id FROM {table} WHERE {where_clause}", tuple(params))
    ids = {row[0] for row in cursor.fetchall()}
    cursor.close()
    dc_conn.close()
    return ids


def fetch_dr_new_records(table, dr_config, existing_ids):
    """Fetch new records from DR not present in DC (by id)."""
    cols = get_columns(table, dr_config)
    filters = []
    params = []

    if 'customer_id' in cols and filter_customer.get('customer_id') is not None:
        filters.append("customer_id = %s")
        params.append(filter_customer['customer_id'])
    if 'cv_crm_id' in cols and filter_customer.get('cv_crm_id') is not None:
        filters.append("cv_crm_id = %s")
        params.append(filter_customer['cv_crm_id'])

    if not filters:
        return []

    where_clause = " AND ".join(filters)
    dr_conn = mysql.connector.connect(**dr_config)
    cursor = dr_conn.cursor()
    cursor.execute(f"SELECT * FROM {table} WHERE {where_clause}", tuple(params))
    all_records = cursor.fetchall()
    cursor.close()
    dr_conn.close()

    # keep only those not in DC by id
    new_records = [r for r in all_records if r[0] not in existing_ids]
    return new_records


def insert_records(table, dc_config, records):
    if not records:
        return 0

    cols = get_columns(table, dc_config)
    non_auto_cols = [col for col in cols if col != "id"]

    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    placeholders = ", ".join(["%s"] * len(non_auto_cols))
    cols_str = ", ".join(non_auto_cols)

    for rec in records:
        values = [rec[i] for i, col in enumerate(cols) if col != "id"]
        cursor.execute(f"INSERT INTO {table} ({cols_str}) VALUES ({placeholders})", values)

    dc_conn.commit()
    cursor.close()
    dc_conn.close()
    return len(records)


def sync_database(db_name):
    print(f"\n=== Syncing database: {db_name} ===")
    dc_config = dc_node.copy()
    dr_config = dr_node.copy()
    dc_config['database'] = db_name
    dr_config['database'] = db_name

    tables = get_tables(dc_config)
    for table in tables:
        print(f"-- Processing table: {table}")
        dc_ids = fetch_dc_records(table, dc_config)
        new_dr_records = fetch_dr_new_records(table, dr_config, dc_ids)
        count = insert_records(table, dc_config, new_dr_records)
        print(f"[{table}] Inserted {count} new rows")


if __name__ == "__main__":
    all_dbs = get_databases(dr_node)
    customer_dbs = filter_databases_by_customer(all_dbs)
    print(f"Databases containing customer data: {customer_dbs}")

    for db in customer_dbs:
        sync_database(db)

