from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
	with TemporaryDirectory(prefix="netpulse-crud-demo-") as temporary_directory:
		database_path = Path(temporary_directory) / "crud-demo.db"
		engine = create_engine(f"sqlite:///{database_path}")
		try:
			Base.metadata.create_all(bind=engine)
			with Session(engine) as session:
				print("Create: insert a sample device with session.add().")
				device = DeviceRow(
					device_id="demo-router-01",
					name="Temporary CRUD demo router",
					device_type="router",
					ip_address="192.168.1.50",
					status="online",
				)
				session.add(device)
				session.commit()

				print("Read: select the sample device from the temporary database.")
				device = session.scalar(
					select(DeviceRow).where(DeviceRow.device_id == "demo-router-01")
				)
				print(f"  {device.device_id}: {device.status}")

				print("Update: change the sample device status to offline.")
				device.status = "offline"
				session.commit()
				print(f"  {device.device_id}: {device.status}")

				print("Delete: remove the sample device with session.delete().")
				session.delete(device)
				session.commit()
				print(
					"  remaining sample:",
					session.get(DeviceRow, "demo-router-01"),
				)
		finally:
			engine.dispose()

	print("The temporary database is removed; production netpulse.db was not used.")


if __name__ == "__main__":
	main()