import enum


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    TEACHER = "teacher"


class StudentStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    TRANSFERRED = "transferred"


class ConsentStatus(str, enum.Enum):
    YES = "yes"
    NO = "no"
    NOT_REQUIRED = "not_required"
    PENDING = "pending"


class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"


class RegisterStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"


class AttendanceStatus(str, enum.Enum):
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"
    EXCUSED = "excused"


class HomeworkStatus(str, enum.Enum):
    COMPLETED = "completed"
    INCOMPLETE = "incomplete"
    EXCUSED = "excused"


class TermPointsStatus(str, enum.Enum):
    CALCULATED = "calculated"
    APPROVED = "approved"


class WalletOwnerType(str, enum.Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class WalletTxType(str, enum.Enum):
    CREDIT = "credit"
    DEBIT = "debit"
    ADJUSTMENT = "adjustment"
