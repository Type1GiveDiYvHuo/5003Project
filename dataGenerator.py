from main import SessionLocal, Warehouse, StorageLocation, User, engine, Base

Base.metadata.create_all(bind=engine)


def seed():
    db = SessionLocal()

    # Create some users
    if not db.query(User).first():
        users = [
            User(username="admin", password="123", role="manager", full_name="Alice Manager"),
            User(username="courier1", password="123", role="courier", full_name="Bob Rider"),
            User(username="client1", password="123", role="customer", full_name="Charlie Customer"),
        ]
        db.add_all(users)

        # Create a warehouse
        w1 = Warehouse(warehouse_code="WH001", warehouse_name="Shanghai Hub", city="Shanghai")
        db.add(w1)
        db.commit()

        # 3. create three shelf
        locs = [
            StorageLocation(warehouse_id=w1.warehouse_id, shelf_code="A01", bin_code="01", status="available"),
            StorageLocation(warehouse_id=w1.warehouse_id, shelf_code="A01", bin_code="02", status="available"),
            StorageLocation(warehouse_id=w1.warehouse_id, shelf_code="B01", bin_code="01", status="occupied"),
        ]
        db.add_all(locs)
        db.commit()
        print("Data Initialized! Login with: admin/123, courier1/123, client1/123")

    db.close()


if __name__ == "__main__":
    seed()