import mysql.connector

# Database connection details
dc_config = {
    'user': 'root',
    'password': '2XMaaaKA',
    'host': '10.17.4.191',
    'database': 'dummy_app'
}

dr_config = {
    'user': 'root',
    'password': '0AtGyK9G',
    'host': '10.17.4.173',
    'database': 'dummy_app'
}

# List of tables to sync
tables = ['orders_1', 'orders_2', 'orders_3']

def get_last_inserted_id(table, customer_id):
    """Get the last inserted ID for a specific customer in DC."""
    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    query = f"SELECT MAX(id) FROM {table} WHERE customer_id = %s"
    cursor.execute(query, (customer_id,))
    last_id = cursor.fetchone()[0] or 0
    cursor.close()
    dc_conn.close()
    return last_id

def get_new_records(table, customer_id, last_id):
    """Get new records from DR that need to be inserted into DC."""
    dr_conn = mysql.connector.connect(**dr_config)
    cursor = dr_conn.cursor()
    query = f"SELECT * FROM {table} WHERE customer_id = %s AND id > %s"
    cursor.execute(query, (customer_id, last_id))
    new_records = cursor.fetchall()
    cursor.close()
    dr_conn.close()
    return new_records

def insert_records_to_dc(table, records):
    """Insert new records into DC, ignoring the auto-increment ID."""
    dc_conn = mysql.connector.connect(**dc_config)
    cursor = dc_conn.cursor()
    insert_query = f"INSERT INTO {table} (customer_id, customer_name, amount, status) VALUES (%s, %s, %s, %s)"
    for record in records:
        cursor.execute(insert_query, (record[1], record[2], record[3], record[4]))
    dc_conn.commit()
    cursor.close()
    dc_conn.close()

def main():
    customer_id = 101  # Change this to any customer_id you want to check
    for table in tables:
        last_id = get_last_inserted_id(table, customer_id)
        print(last_id)
        new_records = get_new_records(table, customer_id, last_id)
        print(new_records)
        if new_records:
            insert_records_to_dc(table, new_records)
            print(f"[{table}] Inserted {len(new_records)} new records for customer {customer_id} into DC.")
        else:
            print(f"[{table}] No new records for customer {customer_id}.")

if __name__ == "__main__":
    main()

