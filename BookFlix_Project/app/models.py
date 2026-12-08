"""Domain models for the BookFlix app.

All models inherit from miniorm.Model and use our custom ORM for database
operations. No SQLAlchemy/SQLModel/Django ORM is used.
"""

from miniorm import (
    BinaryField,
    BooleanField,
    ForeignKey,
    IntegerField,
    Model,
    StringField,
    TextField,
)


class Student(Model):
    """Represents a student in the management system."""

    id = IntegerField(primary_key=True)
    name = StringField(max_length=100)
    email = StringField(max_length=200, null=True)
    age = IntegerField(null=True)
    course = StringField(max_length=100, null=True)  # simple text course name
    interests = StringField(max_length=400, null=True)
    is_active = BooleanField(default=True)

    def __repr__(self):  # pragma: no cover - cosmetic
        return f"<Student id={self.id} name={self.name}>"


class Book(Model):
    """Represents a book in the library catalog."""

    id = IntegerField(primary_key=True)
    title = StringField(max_length=200, null=False)
    author = StringField(max_length=150, null=False)
    isbn = StringField(max_length=30, null=True)
    book_type = StringField(max_length=80, null=False)
    is_active = BooleanField(default=True)
    total_copies = IntegerField(null=False, default=1)
    description = TextField(null=True)
    publication_year = IntegerField(null=True)
    cover_image = BinaryField(null=True)
    cover_media_type = StringField(max_length=30, null=True)

    def __repr__(self):  # pragma: no cover - cosmetic
        return f"<Book id={self.id} title={self.title}>"


class BookLoan(Model):
    """Records a book checkout and its return status."""

    id = IntegerField(primary_key=True)
    book_id = ForeignKey(to="Book", null=False)
    student_id = ForeignKey(to="Student", null=False)
    issued_on = StringField(max_length=10, null=False)
    due_on = StringField(max_length=10, null=False)
    returned_on = StringField(max_length=10, null=True)

    def __repr__(self):  # pragma: no cover - cosmetic
        return f"<BookLoan id={self.id} book={self.book_id} student={self.student_id}>"


class FinePayment(Model):
    """Records a member's payment toward an overdue-book fine."""

    __tablename__ = "fine_payment"

    id = IntegerField(primary_key=True)
    loan_id = ForeignKey(to="BookLoan", null=False)
    amount_paise = IntegerField(null=False)
    paid_on = StringField(max_length=10, null=False)

    def __repr__(self):  # pragma: no cover - cosmetic
        return f"<FinePayment id={self.id} loan={self.loan_id} amount={self.amount_paise}>"


class Reservation(Model):
    """Records a member's place in a book's reservation queue."""

    id = IntegerField(primary_key=True)
    book_id = ForeignKey(to="Book", null=False)
    student_id = ForeignKey(to="Student", null=False)
    reserved_on = StringField(max_length=10, null=False)
    status = StringField(max_length=20, null=False, default="waiting")
    ready_on = StringField(max_length=10, null=True)
    fulfilled_on = StringField(max_length=10, null=True)
    cancelled_on = StringField(max_length=10, null=True)

    def __repr__(self):  # pragma: no cover - cosmetic
        return f"<Reservation id={self.id} book={self.book_id} status={self.status}>"