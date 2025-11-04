import os
import sys
import time
from getpass import getpass
from datetime import date, datetime
from contextlib import contextmanager

import mysql.connector
import pandas as pd
import matplotlib.pyplot as plt

# -------------------------
# Global configuration
# -------------------------
DB_USER = None
DB_PASS = None
DB_HOST = "localhost"
DB_NAME = "student_db"

CSV_STUDENTS = "students_data.csv"
CSV_PERFORMANCE = "performance_report.csv"
ACTIVITY_LOG = "activity_log.txt"

# -------------------------
# Utility helpers
# -------------------------
def log_action(action: str):
    try:
        with open(ACTIVITY_LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat()} - {action}\n")
    except Exception:
        pass  # never crash the app for logging errors

@contextmanager
def get_connection(use_db=True):
    """
    Context manager for MySQL connection. If use_db is False, it connects without specifying a database.
    """
    conn = None
    try:
        if use_db:
            conn = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME)
        else:
            conn = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS)
        yield conn
    finally:
        if conn:
            conn.close()

def print_dataframe(df: pd.DataFrame):
    """
    Print a pandas DataFrame to console in a readable form.
    """
    if df.empty:
        print("⚠️  (empty result)")
    else:
        # convert NaN to empty for nicer printing
        df = df.fillna("")
        print(df.to_string(index=False))

# -------------------------
# Database & Table Setup
# -------------------------
def ensure_database_and_tables():
    try:
        # Create database if not exists
        with get_connection(use_db=False) as conn:
            cur = conn.cursor()
            cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
            conn.commit()
            cur.close()

        # Create tables inside the database
        with get_connection(use_db=True) as conn:
            cur = conn.cursor()
            cur.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id INT AUTO_INCREMENT PRIMARY KEY,
                course_name VARCHAR(100),
                code VARCHAR(20),
                credits INT
            )
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100),
                age INT,
                email VARCHAR(100),
                course_id INT,
                marks_avg FLOAT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE SET NULL
            )
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS marks (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT,
                assessment_name VARCHAR(100),
                score FLOAT,
                max_score FLOAT,
                date DATE,
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT,
                date DATE,
                status VARCHAR(10),
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """)
            conn.commit()
            cur.close()
        print("🧱 Database and tables are ready.")
        log_action("Ensured database and tables exist")
    except Exception as e:
        print("❌ Error ensuring database/tables:", e)
        raise

# -------------------------
# Student CRUD operations
# -------------------------
def add_student():
    try:
        name = input("Enter student name: ").strip()
        if not name:
            print("⚠️ Name cannot be empty.")
            return
        try:
            age = int(input("Enter student age: ").strip())
        except ValueError:
            print("❌ Invalid age. Must be an integer.")
            return
        email = input("Enter student email: ").strip()
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO students (name, age, email) VALUES (%s, %s, %s)", (name, age, email))
            conn.commit()
            cur.close()
        print(f"✅ Student '{name}' added successfully!")
        log_action(f"Added student: {name}, age={age}, email={email}")
    except Exception as e:
        print("❌ Error adding student:", e)

def view_students():
    try:
        with get_connection() as conn:
            df = pd.read_sql("SELECT id, name, age, email, IFNULL(marks_avg, '') AS marks_avg FROM students", conn)
            if df.empty:
                print("⚠️ No students found in the database.")
            else:
                print("📋 List of Students:")
                print_dataframe(df)
    except Exception as e:
        print("❌ Error fetching students:", e)

def update_student():
    try:
        student_id = input("Enter the student ID to update: ").strip()
        if not student_id.isdigit():
            print("❌ ID must be a number.")
            return
        print("Which detail do you want to update?")
        print("1. Name\n2. Age\n3. Email")
        choice = input("Enter choice (1-3): ").strip()
        with get_connection() as conn:
            cur = conn.cursor()
            if choice == "1":
                new_value = input("Enter new name: ").strip()
                cur.execute("UPDATE students SET name = %s WHERE id = %s", (new_value, student_id))
            elif choice == "2":
                try:
                    new_value = int(input("Enter new age: ").strip())
                except ValueError:
                    print("❌ Invalid age.")
                    return
                cur.execute("UPDATE students SET age = %s WHERE id = %s", (new_value, student_id))
            elif choice == "3":
                new_value = input("Enter new email: ").strip()
                cur.execute("UPDATE students SET email = %s WHERE id = %s", (new_value, student_id))
            else:
                print("❌ Invalid choice.")
                return
            conn.commit()
            print("✅ Student record updated successfully!")
            log_action(f"Updated student id={student_id}, field={choice}")
            cur.close()
    except Exception as e:
        print("❌ Error updating student:", e)

def delete_student():
    try:
        student_id = input("Enter the ID of the student to delete: ").strip()
        if not student_id.isdigit():
            print("❌ ID must be a number.")
            return
        confirm = input(f"Are you sure you want to delete student ID {student_id}? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("❌ Deletion cancelled.")
            return
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM students WHERE id = %s", (student_id,))
            conn.commit()
            if cur.rowcount > 0:
                print(f"✅ Student with ID {student_id} deleted successfully!")
                log_action(f"Deleted student id={student_id}")
            else:
                print("⚠️ No student found with that ID.")
            cur.close()
    except Exception as e:
        print("❌ Error deleting student:", e)

# -------------------------
# Search & Sort
# -------------------------
def search_students():
    try:
        print("Search by:")
        print("1. Name")
        print("2. Age range")
        choice = input("Enter choice (1 or 2): ").strip()
        with get_connection() as conn:
            if choice == "1":
                name = input("Enter part or full name to search: ").strip()
                query = "SELECT id, name, age, email FROM students WHERE name LIKE %s"
                df = pd.read_sql(query, conn, params=(f"%{name}%",))
            elif choice == "2":
                try:
                    min_age = int(input("Enter minimum age: ").strip())
                    max_age = int(input("Enter maximum age: ").strip())
                except ValueError:
                    print("❌ Ages must be numbers.")
                    return
                query = "SELECT id, name, age, email FROM students WHERE age BETWEEN %s AND %s"
                df = pd.read_sql(query, conn, params=(min_age, max_age))
            else:
                print("❌ Invalid choice.")
                return
            if df.empty:
                print("⚠️ No matching students found.")
            else:
                print("✅ Matching students found:")
                print_dataframe(df)
    except Exception as e:
        print("❌ Error searching students:", e)

def sort_students():
    try:
        print("Sort students by:")
        print("1. Name (A–Z)")
        print("2. Age (Low–High)")
        print("3. Email (A–Z)")
        choice = input("Enter choice (1–3): ").strip()
        with get_connection() as conn:
            if choice == "1":
                query = "SELECT id, name, age, email FROM students ORDER BY name ASC"
            elif choice == "2":
                query = "SELECT id, name, age, email FROM students ORDER BY age ASC"
            elif choice == "3":
                query = "SELECT id, name, age, email FROM students ORDER BY email ASC"
            else:
                print("❌ Invalid choice.")
                return
            df = pd.read_sql(query, conn)
            if df.empty:
                print("⚠️ No students found in the database.")
            else:
                print("✅ Sorted students:")
                print_dataframe(df)
    except Exception as e:
        print("❌ Error sorting students:", e)

# -------------------------
# CSV Import / Export
# -------------------------
def export_students_to_csv():
    try:
        with get_connection() as conn:
            df = pd.read_sql("SELECT * FROM students", conn)
            if df.empty:
                print("⚠️ No students found to export.")
                return
            df.to_csv(CSV_STUDENTS, index=False)
            print(f"✅ Student data exported successfully to '{CSV_STUDENTS}'!")
            log_action("Exported students to CSV")
    except Exception as e:
        print("❌ Error exporting to CSV:", e)

def import_students_from_csv():
    try:
        df = pd.read_csv(CSV_STUDENTS)
    except FileNotFoundError:
        print(f"❌ The file '{CSV_STUDENTS}' was not found.")
        return
    except Exception as e:
        print("❌ Error reading CSV:", e)
        return

    if df.empty:
        print("⚠️ The CSV file is empty.")
        return

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            for _, row in df.iterrows():
                # handle missing id or invalid id by inserting without id
                sid = row.get("id", None)
                try:
                    sid = int(sid) if pd.notna(sid) and sid != "" else None
                except Exception:
                    sid = None
                name = row.get("name", "")
                age = row.get("age", None)
                try:
                    age = int(age) if pd.notna(age) and age != "" else None
                except Exception:
                    age = None
                email = row.get("email", "")
                if sid:
                    # try to insert with id (only if not exists)
                    try:
                        cur.execute("INSERT INTO students (id, name, age, email) VALUES (%s, %s, %s, %s)",
                                    (sid, name, age, email))
                    except mysql.connector.IntegrityError:
                        # id already exists — do an update instead
                        cur.execute("UPDATE students SET name=%s, age=%s, email=%s WHERE id=%s", (name, age, email, sid))
                else:
                    cur.execute("INSERT INTO students (name, age, email) VALUES (%s, %s, %s)", (name, age, email))
            conn.commit()
            cur.close()
        print("✅ Student data imported successfully from '{0}'!".format(CSV_STUDENTS))
        log_action("Imported students from CSV")
    except Exception as e:
        print("❌ Error importing students:", e)

# -------------------------
# Attendance
# -------------------------
def mark_attendance():
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, name FROM students")
            students = cur.fetchall()
            if not students:
                print("⚠️ No students found. Please add students first.")
                return
            print("\n📋 Student List:")
            for s in students:
                print(f"{s[0]} - {s[1]}")
            try:
                student_id = int(input("\nEnter the Student ID to mark attendance: ").strip())
            except ValueError:
                print("❌ Invalid ID.")
                return
            status = input("Enter attendance status (Present/Absent): ").strip().capitalize()
            if status not in ["Present", "Absent"]:
                print("❌ Invalid status. Please enter 'Present' or 'Absent'.")
                return
            today = date.today()
            cur.execute("INSERT INTO attendance (student_id, date, status) VALUES (%s, %s, %s)",
                        (student_id, today, status))
            conn.commit()
            cur.close()
        print(f"✅ Attendance marked for student ID {student_id} as {status} on {today}")
        log_action(f"Marked attendance for student_id={student_id}, status={status}, date={today}")
    except Exception as e:
        print("❌ Error marking attendance:", e)

def view_attendance():
    try:
        with get_connection() as conn:
            query = """
            SELECT s.id AS student_id, s.name, a.date, a.status
            FROM attendance a
            JOIN students s ON a.student_id = s.id
            ORDER BY a.date DESC
            """
            df = pd.read_sql(query, conn)
            if df.empty:
                print("⚠️ No attendance records found.")
            else:
                print("📅 Attendance Records:")
                print_dataframe(df)
    except Exception as e:
        print("❌ Error viewing attendance:", e)

# -------------------------
# Performance report & grading
# -------------------------
def performance_report():
    try:
        with get_connection() as conn:
            df_students = pd.read_sql("SELECT id, name, IFNULL(marks_avg, 0) AS marks_avg FROM students", conn)
            if df_students.empty:
                print("⚠️ No students found.")
                return
            simulate = input("Do you want to simulate marks for testing? (yes/no): ").strip().lower()
            if simulate == "yes":
                import random
                cur = conn.cursor()
                for i in df_students['id']:
                    marks = random.randint(35, 100)
                    cur.execute("UPDATE students SET marks_avg = %s WHERE id = %s", (marks, i))
                conn.commit()
                cur.close()
                print("✅ Random marks added for all students.")
            df = pd.read_sql("SELECT id, name, IFNULL(marks_avg, 0) AS marks_avg FROM students", conn)

            def get_grade(marks):
                try:
                    m = float(marks)
                except Exception:
                    m = 0.0
                if m >= 90: return "A+"
                elif m >= 80: return "A"
                elif m >= 70: return "B"
                elif m >= 60: return "C"
                elif m >= 50: return "D"
                else: return "F"

            df['Grade'] = df['marks_avg'].apply(lambda x: get_grade(x))
            df = df.sort_values(by='marks_avg', ascending=False).reset_index(drop=True)
            print("\n🏆 Student Performance Report:")
            print_dataframe(df)
            df.to_csv(CSV_PERFORMANCE, index=False)
            print(f"📁 Performance report saved as '{CSV_PERFORMANCE}'.")
            log_action("Generated performance report")
    except Exception as e:
        print("❌ Error generating report:", e)

# -------------------------
# Graphs & Analytics
# -------------------------
def show_grade_chart():
    try:
        df = pd.read_csv(CSV_PERFORMANCE)
    except FileNotFoundError:
        print(f"❌ '{CSV_PERFORMANCE}' not found. Please run performance_report() first.")
        return
    except Exception as e:
        print("❌ Error reading performance CSV:", e)
        return

    if df.empty:
        print("⚠️ No data in performance CSV.")
        return

    plt.figure(figsize=(8, 4))
    plt.bar(df["name"], df["marks_avg"])
    plt.title("Student Marks Comparison")
    plt.xlabel("Student")
    plt.ylabel("Average Marks")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()

def show_graphs():
    try:
        df = pd.read_csv(CSV_PERFORMANCE)
        if df.empty:
            print("⚠️ No data in performance CSV. Please run performance_report() first.")
            return

        # Bar: Marks Comparison
        plt.figure(figsize=(8, 4))
        plt.bar(df['name'], df['marks_avg'], color='skyblue')
        plt.title("Student Marks Comparison")
        plt.xlabel("Student")
        plt.ylabel("Average Marks")
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.show()

        # Bar: Grade Distribution
        plt.figure(figsize=(6, 4))
        df['Grade'].value_counts().plot(kind='bar', color='orange')
        plt.title("Grade Distribution (Bar Chart)")
        plt.xlabel("Grade")
        plt.ylabel("Number of Students")
        plt.tight_layout()
        plt.show()

        # Pie: Grade Distribution
        plt.figure(figsize=(6, 6))
        grade_counts = df['Grade'].value_counts()
        plt.pie(grade_counts, labels=grade_counts.index, autopct='%1.1f%%', startangle=90)
        plt.title("Grade Distribution (Pie Chart)")
        plt.show()

        # Attendance Trend Over Time
        with get_connection() as conn:
            df_att = pd.read_sql("SELECT date, status FROM attendance", conn)
        if not df_att.empty:
            trend = df_att.groupby(['date', 'status']).size().unstack(fill_value=0)
            trend.plot(kind='bar', stacked=True, figsize=(8, 4))
            plt.title("Attendance Trend Over Time")
            plt.xlabel("Date")
            plt.ylabel("Number of Students")
            plt.tight_layout()
            plt.show()
        else:
            print("⚠️ No attendance data found to plot.")
        print("✅ All graphs generated successfully!")
    except FileNotFoundError:
        print("❌ 'performance_report.csv' not found. Please generate the performance report first.")
    except Exception as e:
        print("❌ Error displaying graphs:", e)

# -------------------------
# SQL commands viewer
# -------------------------
def show_sql_commands():
    print("\n============================")
    print("📘 SQL COMMANDS USED")
    print("============================\n")
    print("1️⃣ CREATE DATABASE / TABLE")
    print("   CREATE DATABASE IF NOT EXISTS student_db;")
    print("   CREATE TABLE IF NOT EXISTS students (...);")
    print("\n2️⃣ INSERT")
    print("   INSERT INTO students (name, age, email) VALUES ('Riya', 19, 'riya@gmail.com');")
    print("\n3️⃣ SELECT")
    print("   SELECT id, name, age, email FROM students;")
    print("\n4️⃣ UPDATE")
    print("   UPDATE students SET age = 20 WHERE id = 1;")
    print("\n5️⃣ DELETE")
    print("   DELETE FROM students WHERE id = 1;")
    print("\n============================")
    print("✅ All major MySQL operations are implemented in this project.")
    print("============================")

# -------------------------
# Misc utilities
# -------------------------
def top_students(n=3):
    try:
        df = pd.read_csv(CSV_PERFORMANCE)
    except Exception:
        print("⚠️ Performance CSV not found. Generate performance_report() first.")
        return
    if df.empty:
        print("⚠️ No data in performance CSV.")
        return
    top = df.sort_values(by="marks_avg", ascending=False).head(n)
    print(f"🏆 Top {n} Students:")
    print_dataframe(top)

def attendance_report_by_date():
    try:
        start = input("Enter start date (YYYY-MM-DD): ").strip()
        end = input("Enter end date (YYYY-MM-DD): ").strip()
        # basic validation
        _ = datetime.strptime(start, "%Y-%m-%d")
        _ = datetime.strptime(end, "%Y-%m-%d")
    except Exception:
        print("❌ Invalid date format. Use YYYY-MM-DD.")
        return
    try:
        with get_connection() as conn:
            query = f"""
                SELECT s.name, a.date, a.status
                FROM attendance a
                JOIN students s ON s.id = a.student_id
                WHERE a.date BETWEEN %s AND %s
                ORDER BY a.date DESC
            """
            df = pd.read_sql(query, conn, params=(start, end))
            if df.empty:
                print("⚠️ No attendance records in that range.")
            else:
                print_dataframe(df)
    except Exception as e:
        print("❌ Error fetching attendance report:", e)

def show_summary():
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM students")
            students = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM attendance")
            attendance = cur.fetchone()[0]
            cur.close()
        print(f"📊 Students: {students} | Attendance records: {attendance}")
    except Exception:
        print("📊 Summary not available (maybe DB not initialized)")

# -------------------------
# Main menu (console)
# -------------------------
def ask_db_credentials_once():
    global DB_USER, DB_PASS
    if not DB_USER:
        DB_USER = input("Enter MySQL username (e.g., root): ").strip()
    if not DB_PASS:
        DB_PASS = getpass("Enter MySQL password: ")

def main_menu():
    ask_db_credentials_once()
    try:
        ensure_database_and_tables()
    except Exception:
        print("❌ Cannot continue without database. Check credentials and MySQL server.")
        return

    while True:
        print("\n============================================")
        print("🎓 STUDENT MANAGEMENT SYSTEM")
        print("============================================")
        show_summary()
        print("--------------------------------------------")
        print("1. ➕ Add Student")
        print("2. 👀 View Students")
        print("3. ✏️ Update Student")
        print("4. ❌ Delete Student")
        print("5. 🔍 Search Students")
        print("6. 🔢 Sort Students")
        print("7. 🕒 Mark Attendance")
        print("8. 📅 View Attendance")
        print("9. 🧮 Performance Report")
        print("10. 💾 Export to CSV")
        print("11. 📂 Import from CSV")
        print("12. 📊 Show Grade Charts")
        print("13. 🧠 Show SQL Commands Used")
        print("14. 📊 Show Graphs & Analytics")
        print("15. 🏆 Top Students")
        print("16. 🗂 Attendance Report by Date")
        print("0. 🚪 Exit")
        print("============================================")
        choice = input("Enter your choice: ").strip()
        try:
            if choice == "1":
                add_student()
            elif choice == "2":
                view_students()
            elif choice == "3":
                update_student()
            elif choice == "4":
                delete_student()
            elif choice == "5":
                search_students()
            elif choice == "6":
                sort_students()
            elif choice == "7":
                mark_attendance()
            elif choice == "8":
                view_attendance()
            elif choice == "9":
                performance_report()
            elif choice == "10":
                export_students_to_csv()
            elif choice == "11":
                import_students_from_csv()
            elif choice == "12":
                show_grade_chart()
            elif choice == "13":
                show_sql_commands()
            elif choice == "14":
                show_graphs()
            elif choice == "15":
                top_students()
            elif choice == "16":
                attendance_report_by_date()
            elif choice == "0":
                print("\n💾 Auto-saving data before exit...")
                try:
                    export_students_to_csv()
                    print("✅ Backup completed successfully.")
                except Exception as e:
                    print("⚠️ Could not auto-backup data:", e)
                print("👋 Exiting Student Management System. Goodbye!")
                time.sleep(1)
                break
            else:
                print("❌ Invalid choice. Please try again.")
        except Exception as e:
            print("⚠️ An error occurred:", e)

# -------------------------
# Entry point
# -------------------------
if __name__ == "__main__":
    main_menu()