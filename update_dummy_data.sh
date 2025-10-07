#!/bin/bash

USER="root"
PASS="2XMaaaKA"
DB="dummy_app"
HOST="localhost"

TABLES=("orders_1" "orders_2" "orders_3")

for i in {1..10}; do
  for TABLE in "${TABLES[@]}"; do
    ACTION=$((RANDOM % 2))
    CUSTOMER_ID=$((RANDOM % 100 + 1))  # Simulate 100 different customers

    if [ $ACTION -eq 0 ]; then
      # INSERT
      NAME="Customer_$CUSTOMER_ID"
      AMOUNT=$((RANDOM % 5000 + 100))
      STATUS="PENDING"
      SQL="INSERT INTO $TABLE (customer_id, customer_name, amount, status) VALUES ($CUSTOMER_ID, '$NAME', $AMOUNT, '$STATUS');"
    else
      # UPDATE a random row
      ID=$((RANDOM % 10 + 1))
      STATUS="PAID"
      SQL="UPDATE $TABLE SET status='$STATUS' WHERE id=$ID;"
    fi

    echo "Running on $TABLE: $SQL"
    mysql -u "$USER" -p"$PASS" -h "$HOST" -D "$DB" -e "$SQL"
  done

  sleep 5
done

