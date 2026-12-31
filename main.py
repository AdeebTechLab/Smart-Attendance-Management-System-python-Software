import json
from datetime import date

#Parent Class

class Person():

    def __init__(self, person_id, name):
        self._person_id = person_id
        self._name = name

    def get_info(self):

        return f"ID: {self._person_id} , Name: {self._name}"

#Child Class (Inheritance)

class Student(Person):

    def __init__(self, person_id, name, department):
        super().__init__(person_id, name)
        self._department = department

    def get_info(self):
        return (
            f"ID: {self._person_id}, "
            f"Name: {self._name}, "
            f"Department: {self._department}"
        )

class Attendance():



    def __init__(self):

        self.members = {}
        self.attendance = {}

        self.load_data()
    def register(self, student):

        student_id = student._person_id

        if student_id in self.members :
            print("ID Already Exists!")
            return

        self.members[student_id] =student

        print("Student Added Succesfully")

        self.save_data()

    def display(self):

        if not self.members :

            print("Not Registered!")
            return

        print("=== REGISTERED STUDENTS ===")

        for student in self.members.values():

            print(student.get_info())

    def mark_Attendance(self, student_id, status):

        

        if student_id not in self.members:

            print("Student ID Not Found!")

        if status not in ["Present", "Absent", "Leave"]  :

            print("Invalid Attendance!")

        today = str(date.today())

        if student_id not in self.attendance :
            self.attendance[student_id] = {}

        if today in self.attendance[student_id]:

            print("Attendance already marked for today!")

        self.attendance[student_id][today] = status

        print(f"Attendance Marked Successfully: {status}")

        self.save_data()

    def save_data(self):

        student_data = {}

        for student_id, student in self.members.items():


            student_data [student_id] = {
                "name" : student._name,
                "department" : student._department
            }
        try:
            with open("students.json","w") as file :

                json.dump(student_data, file, indent=4)

            with open("attendance.json","w") as file :
                json.dump(self.attendance, file ,indent=4 )

            print("Saved Successfully! :)")

        except OSError as error :
            print(f"File Saving Error: {error}")
    
    def load_data(self):

        try:
            with open("students.json", "r") as file:
                students_data = json.load(file)

            for student_id, details in students_data.items():

                student = Student(
                    student_id,
                    details["name"],
                    details["department"]
                )

            
                self.members[student_id] = student

        except FileNotFoundError:
            print("Student file not found. Starting fresh.")

        except json.JSONDecodeError:
            print("Student file is empty or corrupted.")

        try:
            with open("attendance.json", "r") as file:
                self.attendance = json.load(file)

        except FileNotFoundError:
            print("Attendance file not found. Starting fresh.")

        except json.JSONDecodeError:
            print("Attendance file is empty or corrupted.")

    def search_id(self, student_id) :

        if student_id not in self.members :
            print("Student ID Not Found :(")

        student = self.members[student_id]

        print("-=== STUDENT DETAILS ===-")
        print(student.get_info())

        records = self.attendance.get(student_id,{})

        if not records :
            print("No Attendance Records Found.")

        print("-=== ATTENDANCE HISTORY ===-")

        for attendance_date, status in records.items() :
            print(f"{attendance_date}: {status}")

    def search_date(self, search_date):

        found = False
        print("-=== ATTENDANCE BY DATE ===-")

        for student_id, records in self.attendance.items():

            if search_date in records:

                student = self.members.get(student_id)

                if student:
                    print(
                        f"Name: {student._name}, "
                        f"ID: {student_id},"
                        f"Status: {records[search_date]}"
                    )

                else:
                    print(
                        f"ID: {student_id}, "
                        f"Status: {records[search_date]}"
                    )

                found = True
            if not found:
                print("No Attendance Records Found About This Date.")

    def report(self):

        print("-=== ATTENDANCE SYSTEM ===-")

        if not self.members:
            print(" Students Not Registered :(")

        for student_id, student in self.members.items():

            records = self.attendance.get(student_id,{})

            present = list(records.values()).count("Present")
            absent = list(records.values()).count("Absent")
            leave = list(records.values()).count("Leave")

            total_days = present + absent

            if total_days >= 0 :
                percentage = (present / total_days) * 100

            else:
                percentage = 0

            print("=====================================")  
            print(f"Student Name: {student._name}")
            print(f"Student ID: {student_id}")
            print(f"Department: {student._department}")
            print(f"Present Days: {present}")
            print(f"Absent Days: {absent}")
            print(f"Leave Days: {leave}")
            print(f"Total Working Days: {total_days}")

            print(f"Attendance Percentage: {percentage:.2f}%")

            if total_days >= 0:
                print("No Attendance Records Are Available")

            elif percentage < 75:
                print("WARNING: Attendance Is Below 75%")

            else:
                print("Attendance Is Satisfy")

        print("-=== REPORT COMPLETED ===-")

if __name__ == "__main__":
 if __name__ == "__main__":

# [MAIN MENU]

  def main():
    system = Attendance()

    while True:

        print("-======================-")
        print ("   SMART ATTENDANCE   ")
        print("-======================-")

        print("1. Register New Student")
        print("2. Display All Students")
        print("3. Mark Daily Attendance")
        print("4. Search Student With ID")
        print("5. Search Attendance With Date")
        print("6. Generate Attendance Report")
        print("7. Exit")

        try:
            choice = input("Enter Your Choice: ").strip()

            if choice == "1" :

                student_id = input("Enter Students Id: ").strip()
                name = input ("Enter Students Name: ").strip()
                department = input("Enter Department: ").strip()

                if not student_id or not name or not department:
                    print("All Fields Are Required!")

                student = Student(student_id, name, department)

                system.register(student)

            elif choice == "2" :

                system.display()

            elif choice == "3" :
                student_id = input("Enter Student ID: ").strip()

                print("1. Present")
                print("2. Absent")
                print("3. Leave")

                status_choice = input("Select Status: ").strip()

                statuses = {
                    "1": "Present",
                    "2": "Absent",
                    "3": "Leave"
                }

                if status_choice not in statuses:

                    print("Invalid Status")

                system.mark_Attendance(
                    student_id,
                    statuses[status_choice]
                )

                while True:
                    choice = input("DO You Want To Mark Attendance Next: (Yes/No) ").strip().lower()

                    if choice == "yes".lower():

                        student_id = input("Enter Student ID: ").strip()

                        print("1. Present")
                        print("2. Absent")
                        print("3. Leave")
                        
                        status_choice = input("Select Status: ").strip()
                        
                        statuses = {
                            "1": "Present",
                            "2": "Absent",
                            "3": "Leave"
                         }
                        
                        if status_choice not in statuses:
                        
                            print("Invalid Status")
                        
                        system.mark_Attendance(
                            student_id,
                            statuses[status_choice]
                        )

                    elif choice == "no".lower():

                        print("Thank You :)")
                        break

                    else:
                        print("Please Select (Yes/No)...")
                        

            elif choice == "4" :

                student_id = input("Enter Student's ID: ").strip()

                system.search_id(student_id)

            elif choice == "5" :

                search_date = input("Enter Date In [YYYY-MM-DD]: ").strip()

                try :
                    date.fromisoformat(search_date)
                    system.search_date(search_date)

                except ValueError:
                    print("Invalid Format!")

            elif choice == "6" :

                system.report()

            elif choice == "7" :
                print("Thank You For Using Our -=== ATTENDANCE MANAGEMENT SYSTEM ===- ")
                break

            else:
                print(("Invalid Choice! Please Select From (1-7)."))

        except ValueError:
            print("Invalid Input!")

main()