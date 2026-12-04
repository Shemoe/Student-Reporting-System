# Caribbean High School Student Reporting System

A desktop app for managing students, subjects and grades at Caribbean High School, and for producing report cards as PDFs. Built as the ITT212 Python Programming major project by the Numpy Ninjas team.

**Authors:** Shemoe Collash and Domonic Miller

Link to video walkthrough: https://drive.google.com/drive/folders/1ETFzkVr-y8THo8epfyPyET2H67_zERTH?usp=sharing

## Features

**Administrator**
- Add, update, delete and search students by ID, first name or last name
- Add, rename and delete subjects
- View school records and generate PDF report cards

**Teacher**
- Enter and update grades for any student and subject
- View student records and generate PDF report cards

**Both roles**
- "My Summary" window showing the logged-in user's details
- Text report summary for any student

## Requirements

- Python 3
- tkinter, for the windows (included with Python on Windows and macOS; on Linux you may need to install `python3-tk`)
- sqlite3, for the database (included with Python)
- ReportLab, for PDF report cards (optional, install with `python -m pip install reportlab`)

## Setup

1. These files should be in the same folder:
   - `Numpy_Ninjas-ReportingSystem.py`
   - `school_logo.png` 

2. Run the program:

```
python Numpy_Ninjas-ReportingSystem.py
```

On first run, the app creates `reporting_system.db` in the same folder and adds the default subjects. A `Reports` folder is created the first time you make a PDF. Everything is saved next to the program, so it works no matter which folder you start it from.

## Default Logins

| Role          | Username | Password | Staff ID |
|---------------|----------|----------|----------|
| Administrator | admin    | 12345    | ADM001   |
| Teacher       | teacher  | 12345    | TCH001   |

Change these before using the system with real data. The accounts are created in code (`create_default_accounts()`), and the app has no screen for changing passwords yet.

## Grades

Each subject has four assessments:

| Assessment    | Weight |
|---------------|--------|
| Coursework    | 30%    |
| Project       | 20%    |
| Mid-Term Exam | 20%    |
| Final Exam    | 30%    |

- **Subject average:** the weighted average of the grades entered for that subject.
- **Missing grades:** an assessment with no grade is left out, and the remaining weights are scaled up. A missing grade never counts as zero.
- **Overall average:** the average of the subject averages. Subjects with no grades are skipped.

Performance bands:

| Average          | Letter | Label             |
|------------------|--------|-------------------|
| 90 and above     | A      | Outstanding       |
| 80 to under 90   | B      | Very Good         |
| 70 to under 80   | C      | Good              |
| 60 to under 70   | D      | Satisfactory      |
| Under 60         | F      | Needs Improvement |

The default subjects are Mathematics, English Language, Information Technology, Integrated Science, Social Studies, Spanish, Technical Drawing and Visual Arts. Administrators can add, rename or delete them in the app.

## Input Rules

- **IDs:** letters, digits and hyphens
- **Names:** letters, spaces, hyphens and apostrophes
- **Grade level:** a whole number from 7 to 11
- **Gender:** Male, Female or Other
- **Date of birth (optional):** YYYY-MM-DD, and it must be a real date
- **Parent contact (optional):** digits, spaces, `+` and `-`
- **Grades:** numbers from 0 to 100, decimals allowed

## Entering Grades

Choose a student and a subject, click **Load Existing Grades** to see what is already saved, type the new grades and click **Save Grades**. A blank box keeps the grade that is already saved.

## Report Cards

**Generate Selected PDF** saves `<student ID>_report_card.pdf` in the `Reports` folder. Each card shows the term, exam and average percentages and a grade for every subject, plus the overall average, the performance band and a teacher comment based on that average. A signature line is included at the bottom.

## Configuration

These settings are at the top of the file:

- `SCHOOL_NAME`, `SCHOOL_ADDRESS`, `SCHOOL_MOTTO` and `SCHOOL_CONTACT`: shown on the screens and report cards
- `ACADEMIC_YEAR`: update this each school year (currently `2026-2027`)
- `DEFAULT_SUBJECTS`: the subjects added on first run, when the database has no subjects
- `ASSESSMENT_WEIGHTS`: must add up to 100
- `DATABASE_PATH` and `LOGO_PATH`: file names for the database and the logo

## Database

The `reporting_system.db` file has three tables:

- `students`: personal details for each student
- `subjects`: the list of subjects
- `grades`: one row for each student, subject and assessment

Deleting a student also deletes their grades. Renaming a subject moves its grades to the new name. Deleting a subject deletes its grades.

## Code Structure

The single file is arranged from top to bottom: configuration, validation, grade calculations, the domain model (`Person` and its subclasses), accounts, the data layer (`SchoolRecords`), GUI screens, the PDF report card, and the `ReportingApp` controller.

The file labels its OOP concepts:

- **Abstraction:** `Person` is an abstract class with abstract `role()` and `generate_report()` methods.
- **Encapsulation:** attributes are private (for example `__name`) and are accessed through properties.
- **Inheritance:** `Student`, `Teacher` and `Administrator` inherit from `Person`.
- **Polymorphism:** `role()`, `display_information()` and `generate_report()` behave differently in each subclass. `DashboardScreen.show_summary()` calls them on whichever user is logged in.

## Security

Passwords are stored as salted PBKDF2-SHA256 hashes with 100,000 iterations, not as plain text.

## Known Limitations

- Students cannot log in. Only staff accounts exist.
- Passwords cannot be changed in the app.
- There is no way to assign teachers to specific subjects, so any teacher can enter grades for any subject.
- Once a grade is saved, it cannot be cleared. Blank boxes keep the existing grade.
