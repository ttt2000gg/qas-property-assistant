import pandas as pd
from pydantic import BaseModel
from typing import List

class Property(BaseModel):
    property_type: str
    location: str
    price: str
    area: str
    phone: str
    link: str

def load_properties_from_excel(file_path: str) -> List[Property]:
    df = pd.read_excel(file_path)
    properties = []
    for _, row in df.iterrows():
        properties.append(Property(
            property_type=row["Property Type"],
            location=row["Location"],
            price=row["Price"],
            area=row["Area"],
            phone=row["Phone Number"],
            link=row["Link"]
        ))
    return properties