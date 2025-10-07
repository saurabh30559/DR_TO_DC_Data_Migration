#!/bin/bash

USER="root"
PASS="0AtGyK9G"
DB="dummy_app"
HOST="localhost"

TABLES=("orders_1" "orders_2" "orders_3")

# Set the spekcific customer ID and name you want to insert for
CUSTOMER_ID=50
NAME="Customer_50"

for i in {1..10}; do
  for TABLE in "${TABLES[@]}"; do
    ACTION=$((RANDOM % 2))

    if [ $ACTION -eq 0 ]; then
      # INSERT for fixed customer
      AMOUNT=$((RANDOM % 5000 + 100))
      STATUS="PENDING"
      SQL="INSERT INTO $TABLE (customer_id, customer_name, amount, status) VALUES ($CUSTOMER_ID, '$NAME', $AMOUNT, '$STATUS');"
    else
      # UPDATE a random row, this still targets any row by ID
      ID=$((RANDOM % 10 + 1))
      STATUS="PAID"
      SQL="UPDATE $TABLE SET status='$STATUS' WHERE id=$ID AND customer_id=$CUSTOMER_ID;"
    fi

    echo "Running on $TABLE: $SQL"
    mysql -u "$USER" -p"$PASS" -h "$HOST" -D "$DB" -e "$SQL"
  done

  sleep 5
done
