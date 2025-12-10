from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, DECIMAL, DateTime, ForeignKey
from sqlalchemy.orm import sessionmaker, Session, relationship, declarative_base
from datetime import datetime
from pydantic import BaseModel
from typing import Optional

# 数据库连接
SQLALCHEMY_DATABASE_URL = "mysql+mysqlconnector://root:Mym771220@localhost/logistics_db"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Define the Class User
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(50), nullable=False)
    role = Column(String(20), nullable=False) # 'manager', 'courier', 'customer'
    full_name = Column(String(100))

# Define the Class Warehouse
class Warehouse(Base):
    __tablename__ = "warehouse"
    warehouse_id = Column(Integer, primary_key=True, index=True)
    warehouse_code = Column(String(20), unique=True)
    warehouse_name = Column(String(100))
    city = Column(String(50))
    address = Column(String(200))
    province = Column(String(50))
    locations = relationship("StorageLocation", back_populates="warehouse", lazy='joined')


# Define the Class Shelf
class StorageLocation(Base):
    __tablename__ = "storage_location"
    location_id = Column(Integer, primary_key=True, index=True)
    warehouse_id = Column(Integer, ForeignKey("warehouse.warehouse_id"))
    shelf_code = Column(String(20))
    bin_code = Column(String(20))
    status = Column(String(20), default='available')

    warehouse = relationship("Warehouse", back_populates="locations")

    parcels = relationship("Parcel", backref="location", lazy='joined')


# Parcel Class
class Parcel(Base):
    __tablename__ = "parcel"
    parcel_id = Column(String(50), primary_key=True)
    tracking_number = Column(String(100), unique=True)
    weight = Column(DECIMAL(8, 3))
    current_status = Column(String(50), default='received')
    sender_id = Column(Integer, default=1)
    recipient_id = Column(Integer, default=1)
    current_location_id = Column(Integer, ForeignKey("storage_location.location_id"), nullable=True)

    courier_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.now)

class LoginReq(BaseModel):
    username: str
    password: str

class ParcelCreate(BaseModel):
    parcel_id: str
    tracking_number: str
    weight: float
    sender_id: int
    recipient_id: int

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Login interface
@app.post("/login")
def login(req: LoginReq, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username, User.password == req.password).first()
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    return {"id": user.id, "username": user.username, "role": user.role, "full_name": user.full_name}

@app.get("/warehouses")
def get_warehouses(db: Session = Depends(get_db)):
    return db.query(Warehouse).all()

@app.post("/parcels/")
def receive_parcel(parcel: ParcelCreate, db: Session = Depends(get_db)):
    # 如果存在则报错
    if db.query(Parcel).filter(Parcel.tracking_number == parcel.tracking_number).first():
        raise HTTPException(status_code=400, detail="Tracking number exists")
    db_parcel = Parcel(**parcel.dict(), current_status='received')
    db.add(db_parcel)
    db.commit()
    return db_parcel

@app.post("/parcels/{parcel_id}/allocate/{location_id}")

@app.post("/parcels/{parcel_id}/allocate/{location_id}")
def allocate_parcel(parcel_id: str, location_id: int, db: Session = Depends(get_db)):
    # 1. 获取包裹和库位
    parcel = db.query(Parcel).filter(Parcel.parcel_id == parcel_id).first()
    location = db.query(StorageLocation).filter(StorageLocation.location_id == location_id).first()

    if not parcel or not location:
        raise HTTPException(status_code=404, detail="Parcel or Location not found")


    # 2. 检查当前库位里的包裹数量
    current_count = len(location.parcels)
    MAX_CAPACITY = 5  # 设定最大容量为 5

    if current_count >= MAX_CAPACITY:
        raise HTTPException(status_code=400, detail="Location is FULL (Max 5 items)")

    # 3. 分配位置
    parcel.current_location_id = location_id
    parcel.current_status = 'sorting'  # 在库状态

    # 4. 更新货物架子的状态逻辑
    if current_count + 1 >= MAX_CAPACITY:
        location.status = 'occupied'  # 满了
    else:
        location.status = 'available'  # 还没满，比如 'partial'


    db.commit()
    return {"message": f"Allocated. Capacity: {current_count + 1}/{MAX_CAPACITY}"}

@app.get("/track/{tracking_number}")
def track_parcel(tracking_number: str, db: Session = Depends(get_db)):
    parcel = db.query(Parcel).filter(Parcel.tracking_number == tracking_number).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Not found")
    loc_info = "In Transit"
    if parcel.current_location_id:
        loc = db.query(StorageLocation).filter(StorageLocation.location_id == parcel.current_location_id).first()
        if loc: loc_info = f"Shelf {loc.shelf_code}-{loc.bin_code}"
    return {"tracking_number": parcel.tracking_number, "status": parcel.current_status, "location": loc_info}


# 1. 获取所有快递员列表
@app.get("/users/couriers")
def get_couriers(db: Session = Depends(get_db)):
    return db.query(User).filter(User.role == 'courier').all()


# 2. 分配任务接口
@app.post("/parcels/{parcel_id}/assign/{courier_id}")
def assign_parcel(parcel_id: str, courier_id: int, db: Session = Depends(get_db)):
    parcel = db.query(Parcel).filter(Parcel.parcel_id == parcel_id).first()
    courier = db.query(User).filter(User.id == courier_id).first()

    if not parcel or not courier:
        raise HTTPException(status_code=404, detail="Parcel or Courier not found")

    parcel.courier_id = courier_id
    parcel.current_status = 'out_for_delivery'  # 更新状态为派送中
    # 派送时，包裹会离开货架
    parcel.current_location_id = None

    db.commit()
    return {"message": f"Parcel assigned to {courier.full_name}"}


# 3. 快递员调用接口
@app.get("/my-tasks/{user_id}")
def get_my_tasks(user_id: int, db: Session = Depends(get_db)):
    return db.query(Parcel).filter(Parcel.courier_id == user_id).all()


# 4. 确认送达
@app.post("/parcels/{parcel_id}/deliver")
def mark_delivered(parcel_id: str, db: Session = Depends(get_db)):
    parcel = db.query(Parcel).filter(Parcel.parcel_id == parcel_id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Not found")

    parcel.current_status = 'delivered'
    db.commit()
    return {"message": "Delivered"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)