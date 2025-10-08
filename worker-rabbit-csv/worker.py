import pika
import json
import os
import logging
from io import StringIO
import pandas as pd
import pg8000

# RabbitMQ Configuration
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "user")
RABBITMQ_PW = os.getenv("RABBITMQ_PW", "password")
QUEUE_NAME = 'csv_chunks'

# Database Configuration
DBHOST = os.getenv('DBHOST', 'localhost')
DBUSERNAME = os.getenv('DBUSERNAME', 'myuser')
DBPASSWORD = os.getenv('DBPASSWORD', 'mypassword')
DBNAME = os.getenv('DBNAME', 'mydatabase')
DBPORT = int(os.getenv('DBPORT', '5432'))

# Configure logging
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
logger = logging.getLogger()

# Global variable to hold reassembled data
reassembled_data = []

def create_tables(cursor):
    """Create necessary relational tables."""
    queries = [
        """
        CREATE TABLE IF NOT EXISTS regions (
            id SERIAL PRIMARY KEY,
            region_name VARCHAR(50) UNIQUE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS states (
            id SERIAL PRIMARY KEY,
            state_name VARCHAR(50) UNIQUE,
            region_id INT REFERENCES regions(id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS cities (
            id SERIAL PRIMARY KEY,
            city_name VARCHAR(50),
            state_id INT REFERENCES states(id),
            latitude FLOAT,
            longitude FLOAT,
            UNIQUE (city_name, state_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS customers (
            id SERIAL PRIMARY KEY,
            customer_id VARCHAR(20) UNIQUE,
            customer_name VARCHAR(100),
            segment VARCHAR(50)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY,
            product_id VARCHAR(20) UNIQUE,
            category VARCHAR(50),
            sub_category VARCHAR(50),
            product_name VARCHAR(255)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY,
            order_id VARCHAR(20),
            order_date DATE,
            ship_date DATE,
            ship_mode VARCHAR(50),
            customer_id INT REFERENCES customers(id),
            city_id INT REFERENCES cities(id),
            product_id INT REFERENCES products(id),
            returned VARCHAR(10),
            sales FLOAT,
            quantity INT,
            discount FLOAT,
            profit FLOAT,
            UNIQUE (order_id, product_id)
        );
        """
    ]
    for query in queries:
        cursor.execute(query)

def process_message(ch, method, properties, body):
    """
    Callback function to process messages from the RabbitMQ queue.
    """
    global reassembled_data

    # Decode the CSV chunk
    str_stream = body.decode('utf-8')

    if str_stream == "__EOF__":
        logger.info("EOF marker received. Finalizing...")

        # Reassemble all data
        file_content = b"".join(reassembled_data)
        csv_text = file_content.decode('utf-8')

        if len(reassembled_data) > 1:
            # Process the reassembled CSV
            csvfile = StringIO(csv_text)
            df = pd.read_csv(csvfile)
            logger.info(f"DataFrame constructed: \n{df}")

            # Call a function to create tables and save the DataFrame to the database
            save_to_database(df)

            # Clear the reassembled data
            reassembled_data.clear()
        else:
            logger.warning("Reassembled data has insufficient chunks.")
    else:
        logger.info(f"Received chunk: {body}")
        reassembled_data.append(body)

def save_to_database(df):
    """
    Create tables and save the DataFrame to the database.
    """
    try:
        conn = pg8000.connect(
            user=DBUSERNAME,
            password=DBPASSWORD,
            host=DBHOST,
            port=DBPORT,
            database=DBNAME
        )
        cursor = conn.cursor()

        # Create tables if not exists
        create_tables(cursor)

        # Insert data
        for _, row in df.iterrows():
            insert_data(cursor, row)

        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Data successfully saved to the database.")
    except Exception as e:
        logger.error(f"Error saving to the database: {e}", exc_info=True)

def insert_data(cursor, row):
    """Insert data into the appropriate tables."""
    try:
        # Insert into regions table
        cursor.execute("INSERT INTO regions (region_name) VALUES (%s) ON CONFLICT (region_name) DO NOTHING RETURNING id;", (row['Region'],))
        region_id = cursor.fetchone()[0] if cursor.rowcount > 0 else get_id(cursor, "regions", "region_name", row['Region'])

        # Insert into states table
        cursor.execute("INSERT INTO states (state_name, region_id) VALUES (%s, %s) ON CONFLICT (state_name) DO NOTHING RETURNING id;", (row['State'], region_id))
        state_id = cursor.fetchone()[0] if cursor.rowcount > 0 else get_id(cursor, "states", "state_name", row['State'])

        # Validate latitude and longitude
        latitude = float(row['latitude']) if isinstance(row['latitude'], (str, float, int)) and row['latitude'] else None
        longitude = float(row['longitude']) if isinstance(row['longitude'], (str, float, int)) and row['longitude'] else None


        # Insert into cities table
        cursor.execute("""
            INSERT INTO cities (city_name, state_id, latitude, longitude)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (city_name, state_id) DO NOTHING RETURNING id;
        """, (row['City'], state_id, latitude, longitude))
        city_id = cursor.fetchone()[0] if cursor.rowcount > 0 else get_id(cursor, "cities", "city_name", row['City'], "state_id", state_id)

        # Insert into customers table
        cursor.execute("INSERT INTO customers (customer_id, customer_name, segment) VALUES (%s, %s, %s) ON CONFLICT (customer_id) DO NOTHING RETURNING id;", (row['Customer ID'], row['Customer Name'], row['Segment']))
        customer_id = cursor.fetchone()[0] if cursor.rowcount > 0 else get_id(cursor, "customers", "customer_id", row['Customer ID'])

        # Insert into products table
        cursor.execute("INSERT INTO products (product_id, category, sub_category, product_name) VALUES (%s, %s, %s, %s) ON CONFLICT (product_id) DO NOTHING RETURNING id;", (row['Product ID'], row['Category'], row['Sub-Category'], row['Product Name']))
        product_id = cursor.fetchone()[0] if cursor.rowcount > 0 else get_id(cursor, "products", "product_id", row['Product ID'])

        # Insert into orders table
        cursor.execute("""
            INSERT INTO orders (order_id, order_date, ship_date, ship_mode, customer_id, city_id, product_id, returned, sales, quantity, discount, profit)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (order_id, product_id) DO NOTHING;
        """, (row['Order ID'], row['Order Date'], row['Ship Date'], row['Ship Mode'], customer_id, city_id, product_id, row['Returned'], row['Sales'], row['Quantity'], row['Discount'], row['Profit']))
    except Exception as e:
        logger.error(f"Error inserting row: {e}", exc_info=True)

def get_id(cursor, table, column, value, additional_column=None, additional_value=None):
    """Retrieve an ID from a table based on column value."""
    if additional_column and additional_value:
        cursor.execute(f"SELECT id FROM {table} WHERE {column} = %s AND {additional_column} = %s;", (value, additional_value))
    else:
        cursor.execute(f"SELECT id FROM {table} WHERE {column} = %s;", (value,))
    return cursor.fetchone()[0]

def main():
    """
    Main function to set up RabbitMQ connection and start consuming messages.
    """
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PW)
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host=RABBITMQ_HOST, port=RABBITMQ_PORT, credentials=credentials)
    )
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE_NAME)

    channel.basic_consume(
        queue=QUEUE_NAME,
        on_message_callback=process_message,
        auto_ack=True
    )

    logger.info("Waiting for messages...")
    channel.start_consuming()

if __name__ == "__main__":
    main()
