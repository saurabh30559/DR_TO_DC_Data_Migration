import subprocess
import pymysql
import os

# ---------------- CONFIG ---------------- #
MASTER = {
    "host": "10.17.4.191",
    "user": "root",
    "password": "2XMaaaKA"
}

SLAVE = {
    "host": "10.17.4.173",
    "user": "root",
    "password": "0AtGyK9G"
}

REPL_USER = "repl_user"
REPL_PASS = "repl_pass"

DUMP_FILE = "/tmp/master_dump.sql"

# ---------------- FUNCTIONS ---------------- #

def run_cmd(cmd):
    """Run a shell command."""
    print(f"Running: {cmd}")
    subprocess.check_call(cmd, shell=True)

def get_master_status():
    """Get MASTER binary log file and position."""
    conn = pymysql.connect(**MASTER)
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    cursor.execute("SHOW MASTER STATUS")
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    if not row:
        raise Exception("Master status not available")
    return row["File"], row["Position"]

def reset_slave():
    """Stop and reset slave."""
    conn = pymysql.connect(**SLAVE)
    cursor = conn.cursor()
    cursor.execute("STOP REPLICA")
    cursor.execute("RESET REPLICA ALL")
    cursor.execute("RESET MASTER")
    cursor.close()
    conn.close()
    print("✅ Slave reset complete")

def dump_master():
    """Dump all databases from master."""
    dump_cmd = f"mysqldump -h {MASTER['host']} -u {MASTER['user']} -p{MASTER['password']} --all-databases --master-data=2 > {DUMP_FILE}"
    run_cmd(dump_cmd)
    print(f"✅ Dumped master to {DUMP_FILE}")

def restore_to_slave():
    """Restore dump into slave."""
    restore_cmd = f"mysql -h {SLAVE['host']} -u {SLAVE['user']} -p{SLAVE['password']} < {DUMP_FILE}"
    run_cmd(restore_cmd)
    print("✅ Restored dump into slave")

def configure_replication(file, pos):
    """Configure replication on slave."""
    conn = pymysql.connect(**SLAVE)
    cursor = conn.cursor()
    query = f"""
    CHANGE REPLICATION SOURCE TO
        SOURCE_HOST='{MASTER['host']}',
        SOURCE_USER='{REPL_USER}',
        SOURCE_PASSWORD='{REPL_PASS}',
        SOURCE_LOG_FILE='{file}',
        SOURCE_LOG_POS={pos};
    """
    cursor.execute(query)
    cursor.execute("START REPLICA")
    cursor.close()
    conn.close()
    print("✅ Replication configured and started")

# ---------------- MAIN ---------------- #
if __name__ == "__main__":
    print("🚀 Starting replication reset process")

    # Step 1: Get master binlog info
    file, pos = get_master_status()
    print(f"Master binlog: {file}, Position: {pos}")

    # Step 2: Dump master data
    dump_master()

    # Step 3: Reset slave
    reset_slave()

    # Step 4: Restore dump to slave
    restore_to_slave()

    # Step 5: Configure replication
    configure_replication(file, pos)

    print("🎉 Replication successfully re-established")

