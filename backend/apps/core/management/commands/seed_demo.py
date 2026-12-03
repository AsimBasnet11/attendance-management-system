"""Seed the database with a realistic demo dataset.

Usage:
    python manage.py seed_demo
    python manage.py seed_demo --reset
"""
import random
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.accounts.roles import ensure_roles
from apps.attendance.models import Attendance, AttendanceCorrection
from apps.attendance.services import approve_correction
from apps.leaves.models import LeaveRequest
from apps.leaves.services import approve_leave
from apps.projects.models import Project, ProjectAssignment
from apps.worklogs.models import WorkLog

EMPLOYEES = [
    ("Aarav", "Sharma", "Engineering", "Software Engineer"),
    ("Diya", "Patel", "Engineering", "Senior Software Engineer"),
    ("Vihaan", "Reddy", "Engineering", "Backend Engineer"),
    ("Ananya", "Iyer", "Engineering", "Frontend Engineer"),
    ("Ishaan", "Gupta", "Engineering", "DevOps Engineer"),
    ("Meera", "Krishnan", "Design", "UI/UX Designer"),
    ("Kabir", "Malhotra", "Design", "Product Designer"),
    ("Saanvi", "Joshi", "Design", "Visual Designer"),
    ("Rohan", "Verma", "QA", "QA Engineer"),
    ("Aadhya", "Nair", "QA", "Senior QA Engineer"),
    ("Advait", "Bose", "QA", "Automation Engineer"),
    ("Kiara", "Menon", "Operations", "Operations Executive"),
    ("Arnav", "Chopra", "Operations", "Operations Manager"),
    ("Myra", "Kulkarni", "Operations", "HR Executive"),
    ("Reyansh", "Banerjee", "Sales", "Account Executive"),
    ("Sara", "Khan", "Sales", "Sales Manager"),
    ("Vivaan", "Desai", "Sales", "Business Development"),
    ("Anika", "Rao", "Marketing", "Marketing Executive"),
    ("Dhruv", "Mehta", "Marketing", "Content Strategist"),
    ("Ira", "Sethi", "Marketing", "Social Media Manager"),
    ("Ayaan", "Bhat", "Engineering", "Full Stack Engineer"),
    ("Navya", "Pillai", "Engineering", "Data Engineer"),
    ("Krish", "Agarwal", "Engineering", "Mobile Engineer"),
    ("Pari", "Mishra", "Design", "UX Researcher"),
    ("Yash", "Thakur", "QA", "QA Analyst"),
    ("Riya", "Kapoor", "Operations", "Office Administrator"),
    ("Aryan", "Saxena", "Sales", "Sales Associate"),
    ("Tara", "Ghosh", "Marketing", "Brand Manager"),
    ("Ved", "Rathore", "Engineering", "Security Engineer"),
    ("Zara", "Sheikh", "Design", "Interaction Designer"),
    ("Om", "Pandey", "QA", "Test Engineer"),
    ("Saanchi", "Jain", "Operations", "Recruiter"),
]

PROJECTS = [
    ("PRJ-001", "Customer Portal Revamp", "Northwind Retail", "Rebuild the customer self-service portal."),
    ("PRJ-002", "Mobile Banking App", "FinEdge Bank", "Cross-platform mobile banking application."),
    ("PRJ-003", "Analytics Warehouse", "DataSpring", "Central analytics warehouse and dashboards."),
    ("PRJ-004", "Brand Refresh 2026", "Lumina Studio", "Company-wide brand identity refresh."),
    ("PRJ-005", "Internal Helpdesk", "In-house", "Internal ticketing and support system."),
]

TASKS = [
    "Implemented the dashboard summary widgets and connected them to the API.",
    "Fixed responsive layout issues on the attendance history table.",
    "Reviewed pull requests and resolved merge conflicts in the release branch.",
    "Wrote API tests for leave balance calculations and approval flows.",
    "Refined the project assignment screens with better empty states.",
    "Completed accessibility pass on forms and added keyboard navigation.",
    "Migrated reporting queries and improved dashboard load time.",
    "Prepared sprint demo notes and updated the task board.",
    "Investigated a production bug in the check-out calculation and shipped a fix.",
    "Updated documentation for the REST endpoints and local setup.",
]


def local_dt(day, hour, minute=0):
    naive = datetime.combine(day, time(hour, minute))
    return timezone.make_aware(naive, timezone.get_current_timezone())


class Command(BaseCommand):
    help = "Create demo roles, 35 users, projects, attendance, leaves, corrections and work logs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all existing users and projects before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)
        ensure_roles()

        if User.objects.exists():
            if not options["reset"]:
                raise CommandError(
                    "The database already contains users. Use --reset to wipe and reseed."
                )
            User.objects.all().delete()
            Project.objects.all().delete()

        roles = {role.slug: role for role in Role.objects.all()}
        if not roles:
            raise CommandError("Roles were not created. Run migrations first.")

        admin = self._create_user(
            "admin", "System", "Administrator", "admin@example.com", "EMP0001",
            roles["administrator"], "Admin@12345", "Administration", "System Administrator",
            is_staff=True, is_superuser=True,
        )
        supervisor = self._create_user(
            "supervisor", "Priya", "Nair", "supervisor@example.com", "EMP0002",
            roles["supervisor"], "Password@123", "Operations", "Attendance Supervisor",
        )
        manager = self._create_user(
            "manager", "Arjun", "Mehta", "manager@example.com", "EMP0003",
            roles["project_manager"], "Password@123", "Delivery", "Project Manager",
        )

        employees = []
        for index, (first, last, department, designation) in enumerate(EMPLOYEES, start=4):
            username = f"emp{index - 3:02d}"
            employees.append(
                self._create_user(
                    username, first, last, f"{username}@example.com", f"EMP{index:04d}",
                    roles["employee"], "Password@123", department, designation,
                )
            )

        projects = self._create_projects(manager)
        self._assign_members(projects, employees, manager)
        self._create_attendance(employees + [supervisor, manager, admin])
        self._create_leaves(employees, admin)
        self._create_corrections(employees, supervisor)
        self._create_worklogs(employees, projects)

        self.stdout.write(self.style.SUCCESS("Demo data created successfully."))
        self.stdout.write("")
        self.stdout.write("Sign-in accounts:")
        self.stdout.write("  Administrator : admin / Admin@12345")
        self.stdout.write("  Supervisor    : supervisor / Password@123")
        self.stdout.write("  Project Mgr   : manager / Password@123")
        self.stdout.write("  Employees     : emp01 ... emp32 / Password@123")
        self.stdout.write("")
        self.stdout.write("The administrator can sign in at http://localhost:5173")

    def _create_user(
        self, username, first, last, email, code, role, password, department, designation,
        is_staff=False, is_superuser=False,
    ):
        user = User(
            username=username,
            first_name=first,
            last_name=last,
            email=email,
            employee_code=code,
            role=role,
            department=department,
            designation=designation,
            is_staff=is_staff,
            is_superuser=is_superuser,
            date_of_joining=date(2023, 1, 1) + timedelta(days=random.randint(0, 800)),
        )
        user.set_password(password)
        user.save()
        return user

    def _create_projects(self, manager):
        projects = []
        for code, name, client, description in PROJECTS:
            project = Project.objects.create(
                code=code,
                name=name,
                client=client,
                description=description,
                status=Project.Status.ACTIVE,
                start_date=date.today() - timedelta(days=random.randint(30, 120)),
                manager=manager,
                created_by=manager,
            )
            ProjectAssignment.objects.create(
                project=project, user=manager, project_role="Project Manager",
                assigned_by=manager,
            )
            projects.append(project)
        return projects

    def _assign_members(self, projects, employees, manager):
        for index, employee in enumerate(employees):
            primary = projects[index % len(projects)]
            secondary = projects[(index + 2) % len(projects)]
            for project in {primary, secondary}:
                ProjectAssignment.objects.get_or_create(
                    project=project,
                    user=employee,
                    defaults={"project_role": random.choice(["Developer", "QA", "Designer", "Analyst"]), "assigned_by": manager},
                )

    def _create_attendance(self, users):
        today = timezone.localdate()
        start = today - timedelta(days=60)
        day = start
        history_days = []
        while day < today:
            if day.weekday() < 5:
                history_days.append(day)
            day += timedelta(days=1)

        for user in users:
            for day in history_days:
                roll = random.random()
                if roll < 0.04:
                    Attendance.objects.update_or_create(
                        user=user, date=day,
                        defaults={"check_in": None, "check_out": None, "status": Attendance.Status.ABSENT, "source": Attendance.Source.MANUAL},
                    )
                    continue
                if roll < 0.10:
                    check_in = local_dt(day, random.randint(9, 10), random.choice([0, 15, 30, 45]))
                    check_out = local_dt(day, 13, random.choice([15, 30, 45]))
                    break_minutes = 0
                else:
                    check_in = local_dt(day, random.randint(8, 9), random.choice([0, 10, 20, 30, 45]))
                    check_out = local_dt(day, random.randint(17, 19), random.choice([0, 15, 30, 45]))
                    break_minutes = random.choice([30, 40, 45, 60])
                Attendance.objects.update_or_create(
                    user=user,
                    date=day,
                    defaults={
                        "check_in": check_in,
                        "check_out": check_out,
                        "total_break_minutes": break_minutes,
                        "source": Attendance.Source.AUTO,
                    },
                )

        # Today: a few people are still working so the clock actions can be demoed.
        now = timezone.localtime()
        for user in users[:5]:
            check_in = local_dt(today, 9, random.choice([5, 15, 25]))
            if check_in > now:
                check_in = now
            Attendance.objects.update_or_create(
                user=user,
                date=today,
                defaults={"check_in": check_in, "check_out": None, "status": Attendance.Status.PRESENT, "source": Attendance.Source.AUTO},
            )
        if len(users) > 5 and today.weekday() < 5:
            user = users[5]
            check_in = local_dt(today, 9, 20)
            if check_in > now:
                check_in = now
            Attendance.objects.update_or_create(
                user=user,
                date=today,
                defaults={
                    "check_in": check_in,
                    "break_in": now - timedelta(minutes=20),
                    "break_out": None,
                    "status": Attendance.Status.PRESENT,
                    "source": Attendance.Source.AUTO,
                },
            )

    def _create_leaves(self, employees, reviewer):
        today = timezone.localdate()
        past_weekdays = []
        day = today - timedelta(days=1)
        while len(past_weekdays) < 8:
            if day.weekday() < 5:
                past_weekdays.append(day)
            day -= timedelta(days=1)

        full_leave = LeaveRequest.objects.create(
            user=employees[6],
            leave_type=LeaveRequest.Type.FULL_DAY,
            start_date=past_weekdays[0],
            end_date=past_weekdays[0],
            reason="Family commitment that required a full day away from work.",
        )
        approve_leave(full_leave, reviewer, "Approved and recorded.")

        half_leave = LeaveRequest.objects.create(
            user=employees[7],
            leave_type=LeaveRequest.Type.HALF_DAY,
            start_date=past_weekdays[1],
            end_date=past_weekdays[1],
            half_day_period=LeaveRequest.HalfDayPeriod.SECOND,
            reason="Medical appointment in the afternoon.",
        )
        approve_leave(half_leave, reviewer, "Approved.")

        future = today + timedelta(days=3)
        LeaveRequest.objects.create(
            user=employees[8],
            leave_type=LeaveRequest.Type.FULL_DAY,
            start_date=future,
            end_date=future,
            reason="Personal errand planned next week, requesting one day.",
        )

        LeaveRequest.objects.create(
            user=employees[9],
            leave_type=LeaveRequest.Type.EXTRA,
            start_date=today + timedelta(days=10),
            end_date=today + timedelta(days=12),
            reason="Annual family function out of town, requesting three additional days.",
        )

    def _create_corrections(self, employees, supervisor):
        today = timezone.localdate()
        targets = []
        day = today - timedelta(days=2)
        while len(targets) < 4:
            if day.weekday() < 5:
                targets.append(day)
            day -= timedelta(days=1)

        for index, date_value in enumerate(targets[:3]):
            user = employees[index]
            Attendance.objects.update_or_create(
                user=user,
                date=date_value,
                defaults={"check_in": None, "check_out": None, "status": Attendance.Status.ABSENT},
            )
            AttendanceCorrection.objects.create(
                user=user,
                date=date_value,
                requested_check_in=local_dt(date_value, 9, 15),
                requested_check_out=local_dt(date_value, 18, 10),
                reason="I forgot to mark attendance while working from the client office.",
            )

        # One already-approved correction to demonstrate the workflow.
        user = employees[3]
        date_value = targets[3]
        Attendance.objects.update_or_create(
            user=user,
            date=date_value,
            defaults={
                "check_in": local_dt(date_value, 9, 5),
                "check_out": None,
                "status": Attendance.Status.PRESENT,
                "source": Attendance.Source.AUTO,
            },
        )
        correction = AttendanceCorrection.objects.create(
            user=user,
            date=date_value,
            requested_check_out=local_dt(date_value, 18, 30),
            reason="Network outage prevented the check-out action at the end of the day.",
        )
        approve_correction(correction, supervisor, "Verified with the team lead.")

    def _create_worklogs(self, employees, projects):
        today = timezone.localdate()
        for user in employees:
            assignments = list(
                ProjectAssignment.objects.filter(user=user, is_active=True).values_list("project_id", flat=True)
            )
            if not assignments:
                continue
            for offset in range(0, 14):
                day = today - timedelta(days=offset)
                if day.weekday() >= 5:
                    continue
                WorkLog.objects.update_or_create(
                    user=user,
                    project_id=random.choice(assignments),
                    date=day,
                    defaults={
                        "hours": round(random.uniform(1.0, 7.5), 1),
                        "description": random.choice(TASKS),
                    },
                )
