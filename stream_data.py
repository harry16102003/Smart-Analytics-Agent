import os
import random
import time
from datetime import datetime

import pymysql
from dotenv import load_dotenv

# Load database credentials
load_dotenv()

def generate_live_transactions():
    print("🚀 Starting real-time transaction stream... (Press Ctrl+C to stop)")
    
    try:
        # Connect to MySQL database
        connection = pymysql.connect(
            host=os.getenv("DB_HOST"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME")
        )

        statuses = ['cleared', 'pending', 'flagged_fraud']

        with connection:
            with connection.cursor() as cursor:
                while True:
                    # Step A: Generate Realistic Mock Data
                    user_id = random.randint(1000, 9999)
                    
                    # 10% chance of a massive transaction (higher fraud risk)
                    if random.random() > 0.90:  
                        amount = round(random.uniform(1000.0, 5000.0), 2)
                        status = 'flagged_fraud' if random.random() > 0.3 else 'pending'
                    else:
                        amount = round(random.uniform(5.0, 250.0), 2)
                        # Weight standard transactions: 80% cleared, 15% pending, 5% fraud
                        status = random.choices(statuses, weights=[80, 15, 5])[0]

                    current_date = datetime.now().strftime('%Y-%m-%d')
                    
                    # Step B: Insert into the Database
                    # Note: We omit transaction_id assuming it is set to AUTO_INCREMENT
                    sql = """
                        INSERT INTO ecommerce_transactions 
                        (user_id, amount, status, transaction_date) 
                        VALUES (%s, %s, %s, %s)
                    """
                    cursor.execute(sql, (user_id, amount, status, current_date))
                    connection.commit()

                    print(
                        f"✅ Transaction Inserted: User {user_id} | "
                        f"Amount: ${amount:,.2f} | Status: {status}"
                    )
                    
                    # Step C: Pause to simulate real-world web traffic (2 to 5 seconds)
                    time.sleep(random.uniform(2.0, 5.0))
                    
    except KeyboardInterrupt:
        print("\n🛑 Transaction stream gracefully stopped.")
    except Exception as e:
        print(f"\n❌ Database Error: {e}")

if __name__ == "__main__":
    generate_live_transactions()
