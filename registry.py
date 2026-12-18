import os
import pickle
from abc import ABC, abstractmethod
from datetime import date

CHRONIC_DISCOUNT = 0.20
CONTROLLED_FEE = 15.0
MAX_CONTROLLED_QUANTITY = 5


class Prescription(ABC):
    def __init__(self, rx_id, patient, drug, quantity, unit_price, issued=None):
        self.rx_id = rx_id
        self.patient = patient
        self.drug = drug
        self.quantity = quantity
        self.unit_price = unit_price
        self.issued = issued or date.today()

    @property
    @abstractmethod
    def type_name(self):
        pass

    @abstractmethod
    def calculate_cost(self):
        pass

    def _extra_errors(self):
        return []

    def validate(self):
        errors = []
        if not self.patient.strip():
            errors.append("не вказано пацієнта")
        if not self.drug.strip():
            errors.append("не вказано препарат")
        if self.quantity <= 0:
            errors.append("кількість має бути більшою за 0")
        if self.unit_price < 0:
            errors.append("ціна не може бути від'ємною")
        errors.extend(self._extra_errors())
        return errors

    def _base_cost(self):
        return self.quantity * self.unit_price


class StandardPrescription(Prescription):
    @property
    def type_name(self):
        return "Звичайний"

    def calculate_cost(self):
        return self._base_cost()


class ChronicPrescription(Prescription):
    def __init__(self, rx_id, patient, drug, quantity, unit_price,
                 course_months, issued=None):
        super().__init__(rx_id, patient, drug, quantity, unit_price, issued)
        self.course_months = course_months

    @property
    def type_name(self):
        return "Хронічний"

    def _extra_errors(self):
        if self.course_months <= 0:
            return ["тривалість курсу має бути більшою за 0"]
        return []

    def calculate_cost(self):
        return self._base_cost() * (1 - CHRONIC_DISCOUNT)


class ControlledPrescription(Prescription):
    def __init__(self, rx_id, patient, drug, quantity, unit_price,
                 doctor_license, issued=None):
        super().__init__(rx_id, patient, drug, quantity, unit_price, issued)
        self.doctor_license = doctor_license

    @property
    def type_name(self):
        return "Контрольований"

    def _extra_errors(self):
        errors = []
        if not self.doctor_license:
            errors.append("не вказано ліцензію лікаря")
        if self.quantity > MAX_CONTROLLED_QUANTITY:
            errors.append(f"перевищено ліміт {MAX_CONTROLLED_QUANTITY} упаковок")
        return errors

    def calculate_cost(self):
        return self._base_cost() + CONTROLLED_FEE


class RecordStorage(ABC):
    @abstractmethod
    def add(self, record):
        pass

    @abstractmethod
    def get_all(self):
        pass


class InMemoryStorage(RecordStorage):
    def __init__(self):
        self._records = []

    def add(self, record):
        self._records.append(record)

    def get_all(self):
        return list(self._records)


class FileStorage(RecordStorage):
    def __init__(self, path):
        self._path = path
        self._records = []
        if os.path.exists(path):
            with open(path, "rb") as f:
                self._records = pickle.load(f)

    def add(self, record):
        self._records.append(record)
        with open(self._path, "wb") as f:
            pickle.dump(self._records, f)

    def get_all(self):
        return list(self._records)


class ReportFormatter(ABC):
    @abstractmethod
    def format(self, records):
        pass


class TextReport(ReportFormatter):
    def format(self, records):
        lines = []
        for r in records:
            lines.append(f"#{r.rx_id:<4} {r.type_name:<15} {r.patient:<12} "
                         f"{r.drug:<14} {r.calculate_cost():>8.2f} грн")
        return "\n".join(lines)


class CsvReport(ReportFormatter):
    def format(self, records):
        lines = ["id;type;patient;drug;cost"]
        for r in records:
            lines.append(f"{r.rx_id};{r.type_name};{r.patient};"
                         f"{r.drug};{r.calculate_cost():.2f}")
        return "\n".join(lines)


class PrescriptionRegistry:
    def __init__(self, storage: RecordStorage):
        self._storage = storage

    def add(self, record: Prescription):
        errors = record.validate()
        if errors:
            raise ValueError(f"Рецепт #{record.rx_id} не пройшов валідацію: "
                             + "; ".join(errors))
        self._storage.add(record)

    def total_cost(self):
        return sum(r.calculate_cost() for r in self._storage.get_all())

    def make_report(self, formatter: ReportFormatter):
        return formatter.format(self._storage.get_all())


if __name__ == "__main__":
    registry = PrescriptionRegistry(InMemoryStorage())

    registry.add(StandardPrescription(1, "Коваль О.", "Ібупрофен", 2, 80.0))
    registry.add(ChronicPrescription(2, "Мельник І.", "Метформін", 3, 120.0, 6))
    registry.add(ControlledPrescription(3, "Шевчук Т.", "Трамадол", 1, 200.0, "LIC-4412"))

    try:
        registry.add(ControlledPrescription(4, "Бондар Д.", "Морфін", 10, 300.0, ""))
    except ValueError as err:
        print("Помилка:", err, "\n")

    print(registry.make_report(TextReport()))
    print(f"\nРазом: {registry.total_cost():.2f} грн\n")
    print(registry.make_report(CsvReport()))

    if os.path.exists("registry_data.pkl"):
        os.remove("registry_data.pkl")
    file_registry = PrescriptionRegistry(FileStorage("registry_data.pkl"))
    file_registry.add(StandardPrescription(10, "Коваль О.", "Парацетамол", 1, 50.0))
    reloaded = PrescriptionRegistry(FileStorage("registry_data.pkl"))
    print("\nПісля перезавантаження з файлу:")
    print(reloaded.make_report(TextReport()))
    os.remove("registry_data.pkl")