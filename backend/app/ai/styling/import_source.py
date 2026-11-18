"""Future wardrobe import sources. Camera/gallery are implemented; others are contracts."""

from enum import Enum


class ImportSource(str, Enum):
    CAMERA = "camera"
    GALLERY = "gallery"
    BATCH = "batch"
    RECEIPT = "receipt"
    PRODUCT_LINK = "product_link"
    ONLINE_PURCHASE = "online_purchase"
    WORN_PHOTO = "worn_photo"
