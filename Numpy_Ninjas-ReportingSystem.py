"""
Caribbean High School - Student Reporting System
ITT212 Python Programming Major Project

Sections, top to bottom: configuration, validation, grade calculations, the domain
model (Person and its subclasses), accounts, the data layer (SchoolRecords), GUI
screens, the PDF report card, and the ReportingApp controller.

OOP labels (search for these):
    ABSTRACTION   : Person(ABC) with abstract role() and generate_report().
    ENCAPSULATION : private __attributes, accessed through properties.
    INHERITANCE   : Student, Teacher and Administrator inherit from Person.
    POLYMORPHISM  : role(), display_information() and generate_report() differ per subclass.
                    DashboardScreen.show_summary() calls them on any logged-in user.
"""

# GUI: tkinter. Database: sqlite3. PDF: ReportLab, imported only when a PDF is made.
import hashlib
import hmac
import os
import re
import tkinter as tk
from tkinter import ttk
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime
from tkinter import messagebox



SCHOOL_NAME = "Caribbean High School"

SCHOOL_ADDRESS = "31st Avenue, Kingston, Jamaica" 
SCHOOL_MOTTO = "Where learning increases intellectual growth and character development"
SCHOOL_CONTACT = "876-555-5555"
ACADEMIC_YEAR = "2026-2027"  # Update each school year.
DATABASE_PATH = "reporting_system.db"
LOGO_PATH = "school_logo.png"

# Default subjects, created on first run. Admins can change them later.
DEFAULT_SUBJECTS = [
    "Mathematics",
    "English Language",
    "Information Technology",
    "Integrated Science",
    "Social Studies",
    "Spanish",
    "Technical Drawing",
    "Visual Arts",
]

# Share of each subject's final mark. Must total 100.
ASSESSMENT_WEIGHTS = {
    "Coursework": 30,
    "Project": 20,
    "Mid-Term Exam": 20,
    "Final Exam": 30,
}

TERM_ASSESSMENTS = ("Coursework", "Project")
EXAM_ASSESSMENTS = ("Mid-Term Exam", "Final Exam")

VALID_GRADE_LEVELS = (7, 8, 9, 10, 11)
VALID_GENDERS = ("Male", "Female", "Other")


def validate_score(raw_value):
    """Returns the grade as a float, or raise ValueError with a clear message.

    Rejects empty input, negative values, values above 100 and letters.
    """
    text = str(raw_value).strip()

    if text == "":
        raise ValueError("Grade cannot be empty.")
    if text.startswith("-"):
        raise ValueError("Grade cannot be negative.")
    # Digits with an optional decimal part (85, 85.5).
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)?", text):
        raise ValueError(
            "Grade must be a plain number (no letters or symbols).")

    
    score = float(text)
    if score > 100:
        raise ValueError("Grade cannot be above 100.")
    return score


def validate_name(raw_value, label):
    """Names may only contain letters, spaces, hyphens and apostrophes."""
    text = str(raw_value).strip()
    if text == "":
        raise ValueError(f"{label} cannot be empty.")
    if not text.replace(" ", "").replace("-", "").replace("'", "").isalpha():
        raise ValueError(
            f"{label} may only contain letters, spaces, hyphens and apostrophes.")
    return text


def validate_id(raw_value):
    """IDs may contain letters, digits and hyphens."""
    text = str(raw_value).strip()
    if text == "":
        raise ValueError("ID cannot be empty.")
    if not text.replace("-", "").isalnum():
        raise ValueError("ID may only contain letters, digits and hyphens.")
    return text


def validate_grade_level(raw_value):
    """Grade level must be a whole number from 7 to 11."""
    try:
        level = int(raw_value)
    except (TypeError, ValueError):
        raise ValueError("Grade level must be a whole number.")
    if level not in VALID_GRADE_LEVELS:
        raise ValueError("Grade level must be between 7 and 11.")
    return level


def validate_gender(raw_value):
    """Gender must be one of the values in VALID_GENDERS."""
    if raw_value not in VALID_GENDERS:
        raise ValueError(f"Gender must be one of: {', '.join(VALID_GENDERS)}.")
    return raw_value


def clean_date_of_birth(value):
    """Return the date of birth as text, or None if it is left blank.

    Only YYYY-MM-DD is accepted. strptime also rejects impossible dates such as 2026-02-30.
    """
    text = "" if value is None else str(value).strip()
    if text == "":
        return None
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Date of birth must be in the format YYYY-MM-DD.")
    return text


def clean_parent_contact(value):
    """Return the parent contact as text, or None if it is left blank.

    Only digits, spaces, '+' and '-' are accepted.
    """
    text = "" if value is None else str(value).strip()
    if text == "":
        return None
    if not all(ch.isdigit() or ch in "+- " for ch in text):
        raise ValueError("Contact may only contain digits, spaces, '+' and '-'.")
    return text

def hash_password(password, salt=None):
    """Return (salt, digest) using PBKDF2-SHA256. A random salt is made unless one is given."""
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return salt, digest


def weighted_average(assessment_scores):
    """Weighted average of the assessments that HAVE a grade.

    assessment_scores is a dict such as {"Coursework": 80, "Final Exam": 60}.
    Missing assessments are left out and the remaining weights are rescaled,
    so a missing grade never counts as zero.
    Returns None if there are no grades at all.
    """
    total = 0.0
    total_weight = 0

    for assessment, score in assessment_scores.items():
        weight = ASSESSMENT_WEIGHTS[assessment]
        total += score * weight
        total_weight += weight

    if total_weight == 0:
        return None
    return round(total / total_weight, 2)


def performance_level(average):
    """Map an average to a (letter grade, performance label) pair.

    Uses >= thresholds so decimals such as 89.5 still fall into a band.
    The average must not be None.
    """
    if average >= 90:
        return "A", "Outstanding"
    if average >= 80:
        return "B", "Very Good"
    if average >= 70:
        return "C", "Good"
    if average >= 60:
        return "D", "Satisfactory"
    return "F", "Needs Improvement"



# Person (abstract) -> Student, Teacher, Administrator.
class Person(ABC):
    """Abstract base for everyone in the school.

    ABSTRACTION   : cannot be created directly; role() and generate_report() must be implemented.
    ENCAPSULATION : attributes are private (__name) and set through validated properties.
    INHERITANCE   : Student, Teacher and Administrator inherit from this class.
    POLYMORPHISM  : role() and generate_report() are overridden in each subclass.
    """

    def __init__(self, person_id, first_name, last_name):
        # Validated once; no setter, so it cannot change.
        self.__person_id = validate_id(person_id)
        self.first_name = first_name
        self.last_name = last_name

    @property
    def person_id(self):
        return self.__person_id

    @property
    def first_name(self):
        return self.__first_name

    @first_name.setter
    def first_name(self, value):
        self.__first_name = validate_name(value, "First name")

    @property
    def last_name(self):
        return self.__last_name

    @last_name.setter
    def last_name(self, value):
        self.__last_name = validate_name(value, "Last name")

    def full_name(self):
        """Return 'First Last'."""
        return f"{self.__first_name} {self.__last_name}"

    @abstractmethod
    def role(self):
        """Return the role name, for example 'Student'."""

    @abstractmethod
    def generate_report(self, records):
        """Return a text report. Each subclass produces a different one."""

    def display_information(self):
        """Return the basic details. Subclasses call this with super() and add to it."""
        return (f"Role: {self.role()}\n"
                f"ID: {self.person_id}\n"
                f"Name: {self.full_name()}")


class Student(Person):
    """A learner with personal details and private subject scores.

    INHERITANCE  : reuses person_id, names and display_information() from Person.
    ENCAPSULATION: scores are private; read with get_score(), write with set_score().
    POLYMORPHISM : overrides role(), display_information() and generate_report().
    """

    def __init__(self, student_id, first_name, last_name, gender, grade_level,
                 date_of_birth=None, parent_contact=None):
        super().__init__(student_id, first_name, last_name)
        # Set through the validating setters.
        self.gender = gender
        self.grade_level = grade_level
        self.date_of_birth = date_of_birth
        self.parent_contact = parent_contact
        self.__scores = {}

    @property
    def gender(self):
        return self.__gender

    @gender.setter
    def gender(self, value):
        self.__gender = validate_gender(value)

    @property
    def grade_level(self):
        return self.__grade_level

    @grade_level.setter
    def grade_level(self, value):
        self.__grade_level = validate_grade_level(value)

    @property
    def date_of_birth(self):
        return self.__date_of_birth

    @date_of_birth.setter
    def date_of_birth(self, value):
        """Optional. If a value is given it must be in YYYY-MM-DD format."""
        self.__date_of_birth = clean_date_of_birth(value)

    @property
    def parent_contact(self):
        return self.__parent_contact

    @parent_contact.setter
    def parent_contact(self, value):
        """Optional. Digits, spaces, '+' and '-' only."""
        self.__parent_contact = clean_parent_contact(value)

    def update_details(self, first_name, last_name, gender, grade_level,
                       date_of_birth, parent_contact):
        """Change this student's details.

        Every value is checked before anything is changed, so one bad value
        leaves the student exactly as it was.
        """
        new_first = validate_name(first_name, "First name")
        new_last = validate_name(last_name, "Last name")
        new_gender = validate_gender(gender)
        new_level = validate_grade_level(grade_level)
        new_dob = clean_date_of_birth(date_of_birth)
        new_contact = clean_parent_contact(parent_contact)
        self.first_name = new_first
        self.last_name = new_last
        self.gender = new_gender
        self.grade_level = new_level
        self.date_of_birth = new_dob
        self.parent_contact = new_contact

    def rename_subject(self, old_name, new_name):
        """Move this student's scores from the old subject name to the new one."""
        if old_name in self.__scores:
            self.__scores[new_name] = self.__scores.pop(old_name)

    def remove_subject(self, subject):
        """Forget this student's scores for a subject that has been deleted."""
        self.__scores.pop(subject, None)

    def set_score(self, subject, assessment, raw_value):
        """Validate one grade and store it for a subject."""
        if assessment not in ASSESSMENT_WEIGHTS:
            raise ValueError(f"Unknown assessment: {assessment}")
        score = validate_score(raw_value)
        # Creates the subject's dictionary on first use.
        self.__scores.setdefault(subject, {})[assessment] = score

    def get_score(self, subject, assessment):
        """Return the stored grade, or None if it has not been entered."""
        return self.__scores.get(subject, {}).get(assessment)

    def _average_of(self, subject, assessments):
        """Weighted average for one subject, using only the listed assessments."""
        scores = self.__scores.get(subject, {})
        chosen = {name: score for name,
                  score in scores.items() if name in assessments}
        return weighted_average(chosen)

    def subject_average(self, subject):
        """Weighted average of all entered grades for one subject (None if none)."""
        return self._average_of(subject, ASSESSMENT_WEIGHTS)

    def term_average(self, subject):
        """Term grade % for the report card (coursework and project)."""
        return self._average_of(subject, TERM_ASSESSMENTS)

    def exam_average(self, subject):
        """Exam grade % for the report card (mid-term and final)."""
        return self._average_of(subject, EXAM_ASSESSMENTS)

    def overall_average(self, subjects):
        """Average of the subject averages. Subjects with no grades are left out."""
        averages = [self.subject_average(s) for s in subjects]
        averages = [avg for avg in averages if avg is not None]
        if not averages:
            return None
        return round(sum(averages) / len(averages), 2)

    def role(self):
        return "Student"

    def display_information(self):
        """Overrides Person's version: keeps the base lines and adds student details."""
        return (super().display_information()
                + f"\nGender: {self.gender}"
                + f"\nGrade level: {self.grade_level}"
                + f"\nDate of birth: {self.date_of_birth or 'Not given'}"
                + f"\nParent contact: {self.parent_contact or 'Not given'}")

    def generate_report(self, records):
        """Text summary of this student's results. The PDF comes in Stage 5."""
        lines = [
            f"Report summary: {self.full_name()} (Grade {self.grade_level})"]

        for subject in records.all_subjects():
            avg = self.subject_average(subject)
            if avg is None:
                lines.append(f"  {subject}: no grades entered")
            else:
                letter, label = performance_level(avg)
                lines.append(f"  {subject}: {avg:.2f} ({letter} - {label})")

        overall = self.overall_average(records.all_subjects())
        if overall is None:
            lines.append("Overall average: no grades entered")
        else:
            letter, label = performance_level(overall)
            lines.append(
                f"Overall average: {overall:.2f} ({letter} - {label})")

        return "\n".join(lines)


class Credentials:
    """Username and password for a staff login, kept in one place for Teacher and Administrator.

    The password is stored only as a salted hash.
    """

    def __init__(self, username, password):
        self.username = username
        self.__salt, self.__password_hash = hash_password(password)

    @property
    def username(self):
        return self.__username

    @username.setter
    def username(self, value):
        text = str(value).strip()
        if text == "":
            raise ValueError("Username cannot be empty.")
        self.__username = text

    def check_password(self, password):
        """True if the password matches the stored hash."""
        _, digest = hash_password(password, self.__salt)
        return hmac.compare_digest(digest, self.__password_hash)


class Teacher(Person):
    """Enters grades. Logs in with a username and password.

    INHERITANCE  : reuses the ID and names from Person.
    ENCAPSULATION: the login is kept in a private Credentials object.
    POLYMORPHISM : overrides role(), display_information() and generate_report().
    """

    def __init__(self, staff_id, first_name, last_name, username, password):
        super().__init__(staff_id, first_name, last_name)
        self.__credentials = Credentials(username, password)

    @property
    def username(self):
        return self.__credentials.username

    def check_password(self, password):
        return self.__credentials.check_password(password)

    def role(self):
        return "Teacher"

    def display_information(self):
        return (super().display_information()
                + f"\nUsername: {self.username}"
                + "\nResponsibilities: enter, update and view grades")

    def generate_report(self, records):
        """Grade-entry summary: how many students have at least one grade."""
        students = records.all_students()
        graded = 0
        for student in students:
            if student.overall_average(records.all_subjects()) is not None:
                graded += 1
        return (f"Grade-entry summary for {self.full_name()}\n"
                f"Students with at least one grade: {graded} of {len(students)}")


class Administrator(Person):
    """Manages students and subjects, and generates school-wide reports.

    INHERITANCE  : reuses the ID and names from Person.
    ENCAPSULATION: the login is kept in a private Credentials object.
    POLYMORPHISM : overrides role(), display_information() and generate_report().
    """

    def __init__(self, staff_id, first_name, last_name, username, password):
        super().__init__(staff_id, first_name, last_name)
        self.__credentials = Credentials(username, password)

    @property
    def username(self):
        return self.__credentials.username

    def check_password(self, password):
        return self.__credentials.check_password(password)

    def role(self):
        return "Administrator"

    def display_information(self):
        return (super().display_information()
                + f"\nUsername: {self.username}"
                + "\nResponsibilities: manage students and subjects, generate reports")

    def generate_report(self, records):
        """School-wide summary: total students and the count in each grade."""
        students = records.all_students()
        lines = [f"School summary (total students: {len(students)})"]
        for level in VALID_GRADE_LEVELS:
            count = sum(1 for s in students if s.grade_level == level)
            lines.append(f"  Grade {level}: {count} student(s)")
        return "\n".join(lines)


def create_default_accounts():
    """Return the two fixed accounts required by the brief."""
    return [
        Administrator("ADM001", "School", "Admin", "admin", "12345"),
        Teacher("TCH001", "Class", "Teacher", "teacher", "12345"),
    ]


def authenticate(username, password, accounts):
    """Return the matching Teacher or Administrator, or None if the login fails."""
    for account in accounts:
        if account.username == username.strip() and account.check_password(password):
            return account
    return None


class SchoolRecords:
    """All students and subjects, with changes saved to SQLite.

    ENCAPSULATION: __students and __subjects are private; all_subjects() returns a copy.
    """

    def __init__(self, database_path=DATABASE_PATH):
        self.__students = {}
        self.__subjects = list(DEFAULT_SUBJECTS)
        self.database_path = os.path.join(os.path.dirname(
            os.path.abspath(__file__)), database_path)
        self._create_database()
        self._load_database()

    def _connect(self):
        return sqlite3.connect(self.database_path)

    def _create_database(self):
        # 'with' commits on success.
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS students (student_id TEXT PRIMARY KEY, first_name TEXT NOT NULL, last_name TEXT NOT NULL, gender TEXT NOT NULL, grade_level INTEGER NOT NULL, dob TEXT, parent_contact TEXT)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS subjects (subject_name TEXT PRIMARY KEY)")
            connection.execute("CREATE TABLE IF NOT EXISTS grades (student_id TEXT NOT NULL, subject TEXT NOT NULL, assessment TEXT NOT NULL, score REAL NOT NULL, PRIMARY KEY(student_id, subject, assessment), FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE)")
            if connection.execute("SELECT COUNT(*) FROM subjects").fetchone()[0] == 0:
                connection.executemany("INSERT INTO subjects(subject_name) VALUES (?)", [
                                       (subject,) for subject in DEFAULT_SUBJECTS])

    def _load_database(self):
        with self._connect() as connection:
            self.__subjects = [row[0] for row in connection.execute(
                "SELECT subject_name FROM subjects ORDER BY subject_name")]
            for row in connection.execute("SELECT student_id, first_name, last_name, gender, grade_level, dob, parent_contact FROM students"):
                student = Student(*row)
                self.__students[student.person_id] = student
            for student_id, subject, assessment, score in connection.execute("SELECT student_id, subject, assessment, score FROM grades"):
                student = self.__students.get(student_id)
                if student:
                    student.set_score(subject, assessment, score)

    # Save a student; their grades are rewritten.
    def _save_student(self, student):
        with self._connect() as connection:
            connection.execute("INSERT OR REPLACE INTO students VALUES (?, ?, ?, ?, ?, ?, ?)", (student.person_id, student.first_name,
                               student.last_name, student.gender, student.grade_level, student.date_of_birth, student.parent_contact))
            connection.execute(
                "DELETE FROM grades WHERE student_id = ?", (student.person_id,))
            for subject in self.__subjects:
                for assessment in ASSESSMENT_WEIGHTS:
                    score = student.get_score(subject, assessment)
                    if score is not None:
                        connection.execute(
                            "INSERT INTO grades VALUES (?, ?, ?, ?)", (student.person_id, subject, assessment, score))

    def _subject_exists(self, name, ignore=None):
        """True if a subject already has this name, ignoring case.

        'ignore' is a subject name to skip. A rename passes the old name, so a
        change of capitals only (for example 'maths' to 'Maths') is allowed.
        """
        return any(item.lower() == name.lower() and item != ignore
                   for item in self.__subjects)

    def add_subject(self, subject):
        name = str(subject).strip()
        if not name:
            raise ValueError("Subject name cannot be empty.")
        if self._subject_exists(name):
            raise ValueError("That subject already exists.")
        self.__subjects.append(name)
        with self._connect() as connection:
            connection.execute("INSERT INTO subjects VALUES (?)", (name,))

    def edit_subject(self, old_name, new_name):
        # Also moves each student's grades to the new name.
        name = str(new_name).strip()
        if not name:
            raise ValueError("Subject name cannot be empty.")
        if old_name not in self.__subjects:
            raise ValueError("Subject not found.")
        if self._subject_exists(name, ignore=old_name):
            raise ValueError("That subject already exists.")
        index = self.__subjects.index(old_name)
        self.__subjects[index] = name
        for student in self.__students.values():
            student.rename_subject(old_name, name)
        with self._connect() as connection:
            connection.execute(
                "UPDATE subjects SET subject_name = ? WHERE subject_name = ?", (name, old_name))
            connection.execute(
                "UPDATE grades SET subject = ? WHERE subject = ?", (name, old_name))

    def delete_subject(self, subject):
        if subject not in self.__subjects:
            raise ValueError("Subject not found.")
        self.__subjects.remove(subject)
        for student in self.__students.values():
            student.remove_subject(subject)
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM subjects WHERE subject_name = ?", (subject,))
            connection.execute(
                "DELETE FROM grades WHERE subject = ?", (subject,))

    def all_subjects(self):
        """A copy of the subject list, so outside code cannot change it directly."""
        return list(self.__subjects)

    # A copy, so callers can loop safely.
    def all_students(self):
        return list(self.__students.values())

    def get_student(self, student_id):
        """Return the Student with this ID, or None."""
        return self.__students.get(student_id)

    def add_student(self, student):
        if student.person_id in self.__students:
            raise ValueError(
                f"A student with ID {student.person_id} already exists.")
        self.__students[student.person_id] = student
        self._save_student(student)

    def update_student(self, student):
        if student.person_id not in self.__students:
            raise ValueError("Student not found.")
        self.__students[student.person_id] = student
        self._save_student(student)

    def delete_student(self, student_id):
        """Remove a student permanently. The GUI must ask for confirmation first."""
        if student_id not in self.__students:
            raise ValueError("Student not found.")
        del self.__students[student_id]
        with self._connect() as connection:
            # Delete grades explicitly: SQLite does not enforce foreign keys here.
            connection.execute(
                "DELETE FROM students WHERE student_id = ?", (student_id,))
            connection.execute(
                "DELETE FROM grades WHERE student_id = ?", (student_id,))

    def search_students(self, field, query):
        """Case-insensitive search. field is 'ID', 'First Name' or 'Last Name'."""
        getters = {
            "ID": lambda s: s.person_id,
            "First Name": lambda s: s.first_name,
            "Last Name": lambda s: s.last_name,
        }
        if field not in getters:
            raise ValueError(f"Cannot search by {field}.")
        text = query.strip().lower()
        if text == "":
            return []
        return [s for s in self.__students.values()
                if text in getters[field](s).lower()]

    def record_score(self, student_id, subject, assessment, raw_value):
        """Teacher entry point: check the student and subject, then save the grade."""
        student = self.get_student(student_id)
        if student is None:
            raise ValueError("Student not found.")
        if subject not in self.__subjects:
            raise ValueError(
                f"'{subject}' is not a subject offered by the school.")
        student.set_score(subject, assessment, raw_value)
        self._save_student(student)


def load_logo(parent):
    """Return the school logo as a Tk image, or None if it cannot be loaded.

    The logo is looked up in the same folder as this file, so the program works
    no matter which folder it is started from. Tk can read PNG and GIF files.
    """
    folder = os.path.dirname(os.path.abspath(__file__))
    try:
        return tk.PhotoImage(master=parent, file=os.path.join(folder, LOGO_PATH))
    except tk.TclError:
        return None


def make_header(parent):
    """Put the logo (or the school name, if there is no logo) at the top of a screen."""
    logo = load_logo(parent)
    if logo is not None:
        label = tk.Label(parent, image=logo)
        # Keep a reference, or Tk drops the image.
        label.image = logo
        label.pack(pady=(0, 10))
    else:
        tk.Label(parent, text=SCHOOL_NAME, font=(
            "Helvetica", 16, "bold")).pack(pady=(0, 10))


def show_report_window(parent, title, text):
    """Show a text report in its own window, with the school logo at the top."""
    window = tk.Toplevel(parent)
    window.title(title)
    make_header(window)
    tk.Label(window, text=text, justify="left", font=("Courier", 10)).pack(padx=20)
    tk.Button(window, text="Close", width=10, command=window.destroy).pack(pady=12)


class LoginScreen(tk.Frame):
    """Login screen with the logo, username and password fields, and Login and Exit buttons.

    INHERITANCE : tk.Frame supplies the widget behaviour; this class adds the login rules.
    """

    def __init__(self, master, accounts, on_success, on_exit):
        super().__init__(master)
        self.accounts = accounts
        self.on_success = on_success
        self.on_exit = on_exit

        make_header(self)

        form = tk.Frame(self)
        form.pack()
        tk.Label(form, text="Username:").grid(
            row=0, column=0, sticky="e", padx=4, pady=4)
        self.username_entry = tk.Entry(form, width=28)
        self.username_entry.grid(row=0, column=1, pady=4)

        tk.Label(form, text="Password:").grid(
            row=1, column=0, sticky="e", padx=4, pady=4)
        self.password_entry = tk.Entry(form, width=28, show="*")
        self.password_entry.grid(row=1, column=1, pady=4)

        buttons = tk.Frame(self)
        buttons.pack(pady=(12, 0))
        tk.Button(buttons, text="Login", width=10,
                  command=self.attempt_login).pack(side="left", padx=6)
        tk.Button(buttons, text="Exit", width=10,
                  command=self.on_exit).pack(side="left", padx=6)

        self.username_entry.bind(
            "<Return>", lambda event: self.attempt_login())
        self.password_entry.bind(
            "<Return>", lambda event: self.attempt_login())
        self.username_entry.focus_set()

    def attempt_login(self):
        """Check the typed details and pass the user on if they are correct."""
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if username == "" or password == "":
            messagebox.showwarning("Missing details",
                                   "Please enter both a username and a password.", parent=self)
            return

        user = authenticate(username, password, self.accounts)
        if user is None:
            messagebox.showerror("Login failed",
                                 "The username or password is incorrect.", parent=self)
            self.password_entry.delete(0, tk.END)
            return

        self.on_success(user)


class DashboardScreen(tk.Frame):
    """Layout shared by every dashboard."""

    def __init__(self, master, user, records, on_logout, app):
        super().__init__(master)

        self.app = app
        self.user = user
        self.records = records
        self.on_logout = on_logout

        make_header(self)

        # POLYMORPHISM: role() differs for each user type.
        tk.Label(
            self,
            text=f"Welcome, {user.full_name()} ({user.role()})",
            font=("Helvetica", 12, "bold")
        ).pack(pady=(0, 10))

        self.body = tk.Frame(self)
        self.body.pack(fill="both", expand=True)

        # Template method: subclasses add their buttons.
        self.build_body()

        # POLYMORPHISM: same button for every user type.
        tk.Button(
            self,
            text="My Summary",
            width=12,
            command=self.show_summary
        ).pack(pady=(10, 0))

        tk.Button(
            self,
            text="Logout",
            width=12,
            command=self.on_logout
        ).pack(pady=(15, 0))

    def build_body(self):
        tk.Label(
            self.body,
            text="This screen is not built yet."
        ).pack()

    def show_summary(self):
        """Show the logged-in user's details and report.

        POLYMORPHISM: self.user is a Teacher or an Administrator. This one method
        works for both, because each class supplies its own display_information()
        and generate_report().
        """
        text = (self.user.display_information() + "\n\n"
                + self.user.generate_report(self.records))
        show_report_window(self, "My Summary", text)


class StudentManagementScreen(tk.Frame):
    """Administrator screen for student CRUD and searching."""

    def __init__(self, master, records, on_back):
        super().__init__(master)
        self.records, self.on_back = records, on_back
        tk.Label(self, text="Manage Students", font=(
            "Helvetica", 15, "bold")).pack(pady=6)
        form = tk.Frame(self)
        form.pack()
        self.field_entries = {}
        # The labels are also the keys used below.
        fields = ("Student ID", "First Name", "Last Name", "Gender",
                  "Grade Level", "Date of Birth (YYYY-MM-DD)", "Parent Contact")
        for row, field in enumerate(fields):
            tk.Label(form, text=field + ":").grid(row=row,
                                                  column=0, sticky="e", padx=4, pady=3)
            entry = tk.Entry(form, width=28)
            entry.grid(row=row, column=1, padx=4, pady=3)
            self.field_entries[field] = entry
        buttons = tk.Frame(self)
        buttons.pack(pady=5)
        for label, command in (("Add", self.add_student), ("Update", self.update_student), ("Delete", self.delete_student), ("Clear", self.clear_form)):
            tk.Button(buttons, text=label, command=command,
                      width=10).pack(side="left", padx=3)
        search = tk.Frame(self)
        search.pack(pady=5)
        self.search_by_combobox = ttk.Combobox(search, values=(
            "ID", "First Name", "Last Name"), state="readonly", width=12)
        self.search_by_combobox.set("ID")
        self.search_by_combobox.pack(side="left")
        self.search_entry = tk.Entry(search, width=20)
        self.search_entry.pack(side="left", padx=4)
        tk.Button(search, text="Search", command=self.search).pack(side="left")
        tk.Button(search, text="View All", command=self.refresh).pack(
            side="left", padx=4)
        self.table = ttk.Treeview(self, columns=(
            "id", "name", "gender", "grade"), show="headings", height=9)
        for col, label in (("id", "Student ID"), ("name", "Student Name"), ("gender", "Gender"), ("grade", "Grade")):
            self.table.heading(col, text=label)
            self.table.column(col, width=125)
        self.table.pack(fill="x", pady=5)
        self.table.bind("<<TreeviewSelect>>", self.select_student)
        tk.Button(self, text="Back to Dashboard",
                  command=self.on_back).pack(pady=6)
        self.refresh()

    def values(self):
        return {key: entry.get().strip() for key, entry in self.field_entries.items()}

    # Build a Student; setters raise ValueError on bad input.
    def student_from_form(self):
        v = self.values()
        return Student(v["Student ID"], v["First Name"], v["Last Name"], v["Gender"], v["Grade Level"], v["Date of Birth (YYYY-MM-DD)"], v["Parent Contact"])

    def add_student(self):
        try:
            self.records.add_student(self.student_from_form())
            self.refresh()
            self.clear_form()
            messagebox.showinfo("Success", "Student added.", parent=self)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Error", str(error), parent=self)

    # The ID cannot be changed here; delete and re-add to change it.
    def update_student(self):
        try:
            values = self.values()
            student_id = values["Student ID"]
            student = self.records.get_student(student_id)
            if student is None:
                raise ValueError(
                    "Select an existing student. Student ID cannot be changed during an update.")
            student.update_details(
                values["First Name"], values["Last Name"], values["Gender"],
                values["Grade Level"], values["Date of Birth (YYYY-MM-DD)"],
                values["Parent Contact"])
            self.records.update_student(student)
            self.refresh()
            messagebox.showinfo("Success", "Student updated.", parent=self)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Error", str(error), parent=self)

    def delete_student(self):
        student_id = self.field_entries["Student ID"].get().strip()
        if not student_id:
            messagebox.showwarning(
                "Select student", "Enter or select a student ID.", parent=self)
            return
        if messagebox.askyesno("Confirm deletion", "Permanently delete this student and grades?", parent=self):
            try:
                self.records.delete_student(student_id)
                self.refresh()
                self.clear_form()
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Error", str(error), parent=self)

    # Redraw; search() passes a filtered list.
    def refresh(self, students=None):
        for item in self.table.get_children():
            self.table.delete(item)
        for student in students if students is not None else self.records.all_students():
            self.table.insert("", "end", values=(
                student.person_id, student.full_name(), student.gender, student.grade_level))

    def search(self):
        self.refresh(self.records.search_students(
            self.search_by_combobox.get(), self.search_entry.get()))

    def select_student(self, event=None):
        selected = self.table.selection()
        if not selected:
            return
        student = self.records.get_student(
            self.table.item(selected[0], "values")[0])
        # Entries hold text.
        vals = (student.person_id, student.first_name, student.last_name, student.gender, str(
            student.grade_level), student.date_of_birth or "", student.parent_contact or "")
        for entry, value in zip(self.field_entries.values(), vals):
            entry.delete(0, tk.END)
            entry.insert(0, value)

    def clear_form(self):
        for entry in self.field_entries.values():
            entry.delete(0, tk.END)


class SubjectManagementScreen(tk.Frame):
    """Administrator screen for adding, renaming and removing subjects."""

    def __init__(self, master, records, on_back):
        super().__init__(master)
        self.records, self.on_back = records, on_back
        tk.Label(self, text="Manage Subjects", font=(
            "Helvetica", 15, "bold")).pack(pady=8)
        self.name_entry = tk.Entry(self, width=35)
        self.name_entry.pack(pady=5)
        buttons = tk.Frame(self)
        buttons.pack(pady=4)
        tk.Button(buttons, text="Add", command=self.add_subject).pack(
            side="left", padx=4)
        tk.Button(buttons, text="Rename Selected",
                  command=self.edit_subject).pack(side="left", padx=4)
        tk.Button(buttons, text="Delete Selected",
                  command=self.delete_subject).pack(side="left", padx=4)
        self.listbox = tk.Listbox(self, width=45, height=12)
        self.listbox.pack(pady=5)
        self.listbox.bind("<<ListboxSelect>>", self.select_subject)
        tk.Button(self, text="Back to Dashboard", command=on_back).pack(pady=5)
        self.refresh()

    def refresh(self):
        self.listbox.delete(0, tk.END)
        for subject in self.records.all_subjects():
            self.listbox.insert(tk.END, subject)

    def selected_subject(self):
        selection = self.listbox.curselection()
        return self.listbox.get(selection[0]) if selection else None

    def select_subject(self, event=None):
        subject = self.selected_subject()
        if subject:
            self.name_entry.delete(0, tk.END)
            self.name_entry.insert(0, subject)

    def add_subject(self):
        try:
            self.records.add_subject(self.name_entry.get())
            self.refresh()
            self.name_entry.delete(0, tk.END)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Error", str(error), parent=self)

    def edit_subject(self):
        old = self.selected_subject()
        if not old:
            messagebox.showwarning(
                "Select subject", "Choose a subject first.", parent=self)
            return
        try:
            self.records.edit_subject(old, self.name_entry.get())
            self.refresh()
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Error", str(error), parent=self)

    def delete_subject(self):
        subject = self.selected_subject()
        if not subject:
            messagebox.showwarning(
                "Select subject", "Choose a subject first.", parent=self)
            return
        if messagebox.askyesno("Confirm", f"Delete {subject} and its grades?", parent=self):
            try:
                self.records.delete_subject(subject)
                self.refresh()
                self.name_entry.delete(0, tk.END)
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Error", str(error), parent=self)


class GradeEntryScreen(tk.Frame):
    """Teacher screen for recording and updating assessment grades."""

    def __init__(self, master, records, on_back):
        super().__init__(master)
        self.records, self.on_back = records, on_back
        tk.Label(self, text="Enter / Update Grades",
                 font=("Helvetica", 15, "bold")).pack(pady=8)
        form = tk.Frame(self)
        form.pack(pady=5)
        tk.Label(form, text="Student ID:").grid(
            row=0, column=0, sticky="e", pady=4)
        # IDs are suggested; typed IDs are checked on save.
        self.student_id_combobox = ttk.Combobox(
            form, values=[s.person_id for s in records.all_students()], width=27)
        self.student_id_combobox.grid(row=0, column=1)
        tk.Label(form, text="Subject:").grid(
            row=1, column=0, sticky="e", pady=4)
        self.subject_combobox = ttk.Combobox(
            form, values=records.all_subjects(), state="readonly", width=27)
        self.subject_combobox.grid(row=1, column=1)
        self.score_entries = {}
        for row, assessment in enumerate(ASSESSMENT_WEIGHTS, start=2):
            tk.Label(form, text=assessment + " (%):").grid(row=row,
                                                           column=0, sticky="e", pady=4)
            entry = tk.Entry(form, width=30)
            entry.grid(row=row, column=1)
            self.score_entries[assessment] = entry
        tk.Button(self, text="Load Existing Grades",
                  command=self.load_scores).pack(pady=3)
        tk.Button(self, text="Save Grades",
                  command=self.save_scores).pack(pady=3)
        self.result_label = tk.Label(self, text="")
        self.result_label.pack(pady=5)
        tk.Button(self, text="Back to Dashboard", command=on_back).pack(pady=5)

    def load_scores(self):
        student = self.records.get_student(self.student_id_combobox.get().strip())
        subject = self.subject_combobox.get()
        if not student or not subject:
            messagebox.showwarning(
                "Missing selection", "Choose a student and subject.", parent=self)
            return
        for assessment, entry in self.score_entries.items():
            entry.delete(0, tk.END)
            score = student.get_score(subject, assessment)
            if score is not None:
                entry.insert(0, str(score))

    # Blank boxes keep their saved grades.
    def save_scores(self):
        student_id, subject = self.student_id_combobox.get().strip(), self.subject_combobox.get()
        if not student_id or not subject:
            messagebox.showwarning(
                "Missing selection", "Choose a student and subject.", parent=self)
            return
        try:
            for assessment, entry in self.score_entries.items():
                if entry.get().strip():
                    self.records.record_score(
                        student_id, subject, assessment, entry.get())
            student = self.records.get_student(student_id)
            average = student.subject_average(subject)
            self.result_label.config(
                text=f"Saved. Subject average: {average if average is not None else 'No grades'}")
            messagebox.showinfo(
                "Saved", "Grades saved successfully.", parent=self)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Error", str(error), parent=self)


class RecordsViewScreen(tk.Frame):
    """Read-only list and report summaries for both staff roles."""

    def __init__(self, master, records, on_back):
        super().__init__(master)
        self.records, self.on_back = records, on_back
        tk.Label(self, text="Student Records", font=(
            "Helvetica", 15, "bold")).pack(pady=8)
        self.table = ttk.Treeview(self, columns=(
            "id", "name", "grade", "average"), show="headings", height=10)
        for col, title in (("id", "ID"), ("name", "Name"), ("grade", "Grade"), ("average", "Overall Average")):
            self.table.heading(col, text=title)
            self.table.column(col, width=135)
        self.table.pack(pady=5)
        tk.Button(self, text="Show Selected Report Summary",
                  command=self.show_report).pack(pady=4)
        tk.Button(self, text="Generate Selected PDF",
                  command=self.generate_pdf).pack(pady=4)
        tk.Button(self, text="Back to Dashboard", command=on_back).pack(pady=5)
        self.refresh()

    def refresh(self):
        for item in self.table.get_children():
            self.table.delete(item)
        for student in self.records.all_students():
            avg = student.overall_average(self.records.all_subjects())
            self.table.insert("", "end", values=(student.person_id, student.full_name(
            ), student.grade_level, "No grades" if avg is None else f"{avg:.2f}%"))

    def selected_student(self):
        selection = self.table.selection()
        if not selection:
            messagebox.showwarning(
                "Select student", "Select a student from the list.", parent=self)
            return None
        return self.records.get_student(self.table.item(selection[0], "values")[0])

    def show_report(self):
        student = self.selected_student()
        if student:
            show_report_window(self, "Report Summary", student.generate_report(self.records))

    def generate_pdf(self):
        student = self.selected_student()
        if not student:
            return
        try:
            _, logo_drawn = generate_pdf_report(student, self.records)
        # ReportLab is optional; show install instructions.
        except ImportError:
            messagebox.showerror(
                "PDF library missing", "Install ReportLab using: python -m pip install reportlab", parent=self)
            return
        except Exception as error:
            messagebox.showerror("PDF error", str(error), parent=self)
            return
        messagebox.showinfo(
            "PDF created", f"Report card saved as {student.person_id}_report_card.pdf in the Reports folder.", parent=self)
        if not logo_drawn:
            messagebox.showwarning(
                "Logo missing", f"{LOGO_PATH} was not found next to this program, so the report was made without the logo.", parent=self)


# Teacher comment for each band, highest first.
TEACHER_COMMENTS = (
    (90, "Excellent work. Keep maintaining your strong performance."),
    (80, "Very good progress. Continue working consistently."),
    (70, "Good effort. Keep practising and reviewing your work."),
    (60, "Satisfactory progress. Focus on improving weaker subjects."),
)


def teacher_comment(average):
    """Return the teacher's comment for an overall average."""
    for threshold, text in TEACHER_COMMENTS:
        if average >= threshold:
            return text
    return "More practice and support are recommended to improve results."


def generate_pdf_report(student, records):
    """Create a formatted PDF report card using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    folder = os.path.dirname(os.path.abspath(__file__))
    output_folder = os.path.join(folder, "Reports")
    os.makedirs(output_folder, exist_ok=True)
    filename = os.path.join(output_folder, f"{student.person_id}_report_card.pdf")
    pdf = canvas.Canvas(filename, pagesize=letter)
    width, height = letter
    pdf.setTitle(f"Report Card - {student.full_name()}")
    pdf.setFont("Helvetica-Bold", 17)
    pdf.drawCentredString(width / 2, height - 50, SCHOOL_NAME)
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, height - 68, SCHOOL_ADDRESS)
    pdf.drawCentredString(width / 2, height - 82, SCHOOL_MOTTO)
    pdf.drawCentredString(width / 2, height - 96, SCHOOL_CONTACT)
    logo = os.path.join(folder, LOGO_PATH)
    logo_drawn = False
    if os.path.exists(logo):
        try:
            pdf.drawImage(logo, 45, height - 105, width=55,
                          height=55, preserveAspectRatio=True, mask="auto")
            logo_drawn = True
        except Exception:
            pass
    y = height - 135
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(45, y, "STUDENT REPORT CARD")
    pdf.setFont("Helvetica", 10)
    y -= 22
    pdf.drawString(
        45, y, f"Student: {student.full_name()}   ID: {student.person_id}")
    y -= 15
    pdf.drawString(
        45, y, f"Grade: {student.grade_level}   Academic Year: {ACADEMIC_YEAR}")
    y -= 25
    columns = [45, 235, 325, 415, 500]
    headings = ["Subject", "Term %", "Exam %", "Average %", "Grade"]
    pdf.setFillColor(colors.lightgrey)
    pdf.rect(40, y - 5, width - 80, 22, fill=1, stroke=0)
    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica-Bold", 9)
    for x, title in zip(columns, headings):
        pdf.drawString(x, y + 2, title)
    y -= 22
    pdf.setFont("Helvetica", 9)
    # One row per subject; missing values show a dash.
    for subject in records.all_subjects():
        term, exam, avg = student.term_average(subject), student.exam_average(
            subject), student.subject_average(subject)
        grade_letter = performance_level(avg)[0] if avg is not None else "—"
        values = [subject[:30], f"{term:.1f}" if term is not None else "—",
                  f"{exam:.1f}" if exam is not None else "—", f"{avg:.1f}" if avg is not None else "—", grade_letter]
        for x, value in zip(columns, values):
            pdf.drawString(x, y, value)
        y -= 18
        if y < 100:
            pdf.showPage()
            y = height - 60
            pdf.setFont("Helvetica", 9)
    # Same rule as the Records screen.
    overall = student.overall_average(records.all_subjects())
    y -= 10
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(45, y, "Overall Average: " +
                   (f"{overall:.2f}%" if overall is not None else "Not available"))
    if overall is not None:
        grade_letter, label = performance_level(overall)
        y -= 18
        pdf.drawString(45, y, f"Performance: {grade_letter} - {label}")
        y -= 24
        pdf.setFont("Helvetica", 10)
        comment = teacher_comment(overall)
        pdf.drawString(45, y, "Teacher Comment: " + comment)
    y -= 45
    pdf.line(45, y, 240, y)
    pdf.drawString(45, y - 15, "Teacher's Signature")
    pdf.save()
    return filename, logo_drawn


class AdministratorDashboard(DashboardScreen):
    def build_body(self):
        tk.Label(
            self.body,
            text="Administrator tasks",
            font=("Helvetica", 11, "underline")
        ).pack()

        tk.Button(
            self.body,
            text="Manage Students",
            width=26,
            command=self.open_students
        ).pack(pady=3)

        tk.Button(
            self.body,
            text="Manage Subjects",
            width=26,
            command=self.open_subjects
        ).pack(pady=3)

        tk.Button(
            self.body,
            text="Generate Reports / View Records",
            width=26,
            command=self.open_records
        ).pack(pady=3)

        tk.Label(
            self.body,
            text="Use the screens to maintain school records.",
            fg="gray"
        ).pack(pady=5)


    def open_students(self):
        self.app.show_screen(
            StudentManagementScreen(
                self.app.root,
                self.records,
                self.app.show_dashboard
            )
        )

    def open_subjects(self):
        self.app.show_screen(
            SubjectManagementScreen(
                self.app.root,
                self.records,
                self.app.show_dashboard
            )
        )

    def open_records(self):
        self.app.show_screen(
            RecordsViewScreen(
                self.app.root,
                self.records,
                self.app.show_dashboard
            )
        )



class TeacherDashboard(DashboardScreen):
    def build_body(self):
        tk.Label(
            self.body,
            text="Teacher tasks",
            font=("Helvetica", 11, "underline")
        ).pack()

        tk.Button(
            self.body,
            text="Enter / Update Grades",
            width=26,
            command=self.open_grades
        ).pack(pady=3)

        tk.Button(
            self.body,
            text="View Student Records",
            width=26,
            command=self.open_records
        ).pack(pady=3)

    def open_grades(self):
        self.app.show_screen(
            GradeEntryScreen(
                self.app.root,
                self.records,
                self.app.show_dashboard
            )
        )

    def open_records(self):
        self.app.show_screen(
            RecordsViewScreen(
                self.app.root,
                self.records,
                self.app.show_dashboard
            )
        )


class ReportingApp:
    """Owns the main window and switches between the login and dashboard screens."""

    def __init__(self, root):
        # One SchoolRecords object for all screens.
        self.root = root
        self.records = SchoolRecords()
        self.accounts = create_default_accounts()
        self.current_screen = None
        self.current_user = None

        root.title(f"{SCHOOL_NAME} - Student Reporting System")
        root.resizable(False, False)

        self.show_login()

    def show_screen(self, screen):
        """Remove the screen on display and show the new one."""
        if self.current_screen is not None:
            self.current_screen.destroy()
        self.current_screen = screen
        screen.pack(padx=30, pady=20)

    def show_login(self):
        self.show_screen(LoginScreen(self.root, self.accounts,
                                     on_success=self.open_dashboard,
                                     on_exit=self.root.destroy))

    def open_dashboard(self, user):
        """Route each user to the dashboard for their role."""
        # show_dashboard() reads this to pick the dashboard.
        self.current_user = user
        self.show_dashboard()

    def show_dashboard(self):
        """Return to the dashboard for the currently logged-in user."""
        if isinstance(self.current_user, Administrator):
            screen = AdministratorDashboard(
                self.root,
                self.current_user,
                self.records,
                self.show_login,
                self
            )
        else:
            screen = TeacherDashboard(
                self.root,
                self.current_user,
                self.records,
                self.show_login,
                self
            )

        self.show_screen(screen)


if __name__ == "__main__":
    root = tk.Tk()
    ReportingApp(root)
    root.mainloop()
