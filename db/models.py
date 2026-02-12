from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import (String, DateTime, DECIMAL, func, CheckConstraint,
                        ForeignKey, Index, Integer, Identity)
from typing import Optional, List
from decimal import Decimal
from enum import Enum


class OrderStatus(str, Enum):
    CREATED = 'created'
    CONFIRMED = 'confirmed'
    SHIPPING = 'shipping'
    DELIVERED = 'delivered'
    CANCELED = 'canceled'


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
        )
    updated_at: Mapped[Optional[DateTime]] = mapped_column(
        DateTime(timezone=True),
        onupdate=func.now()
        )
    

class ActiveMixin:
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    


class Product(Base, TimestampMixin, ActiveMixin):
    '''Модель номенклатуры товаров'''
    __tablename__ = 'products'

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey('categories.id', ondelete='SET NULL'),
        nullable=True
        )
    name: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[int] = mapped_column(nullable=False,
                                          default=0)
    price: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))

    # Связь с таблицей категорий и содержимого заказа 
    category: Mapped['Category'] = relationship(back_populates='products')
    order_items: Mapped[List['OrderItem']] = relationship(
        back_populates='product',
        cascade='all, delete-orphan'
    )

    # Проверка корректности цены и количества товара
    __table_args__ = (
        CheckConstraint('price > 0', name='chk_prod_price_positive'),
        CheckConstraint('quantity >= 0', name='chk_quantity_positive')
    )


class Category(Base, TimestampMixin, ActiveMixin):
    '''Модель категорий товаров'''
    __tablename__ = 'categories'

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    # tree_level: Mapped[int] = mapped_column(nullable=False,
    #                                         default=0,
    #                                         server_default='0')

    # Связь с таблицей товаров
    products: Mapped[List['Product']] = relationship(back_populates='category')


class CategoryClosure(Base):
    '''Модель взаимосвязей категорий товаров'''
    __tablename__ = 'categories_closure'

    ancestor_id: Mapped[int] = mapped_column(
        ForeignKey('categories.id', ondelete='CASCADE'),
        primary_key=True
        )    
    descendant_id: Mapped[int] = mapped_column(
        ForeignKey('categories.id', ondelete='CASCADE'), 
        primary_key=True
        )
    depth: Mapped[int] = mapped_column(nullable=False)

    # Проверка корректности глубины и отсутствия циклческой ссылки
    __table_args__ = (
        CheckConstraint('depth >= 0', name='chk_depth_not_negative'),
        CheckConstraint(
            'NOT (ancestor_id = descendant_id AND depth > 0)',
            name='chk_no_self_cycle'
            )
    )


class Customer(Base, TimestampMixin, ActiveMixin):
    '''Модель покупателя магазина'''
    __tablename__ = 'customers'

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(30))
    family_name: Mapped[str] = mapped_column(String(30))
    patronimic: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)

    postal_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    country: Mapped[str] = mapped_column(String(30), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    city: Mapped[str] = mapped_column(String(30), nullable=True)
    street: Mapped[str] = mapped_column(String(30), nullable=True)
    building: Mapped[str] = mapped_column(String(5), nullable=True)

    @property
    def address(self) -> str:
        '''Сборка адреса из доступных полей'''
        parts = []
        if self.postal_code:
            parts.append(self.postal_code)
        if self.country:
            parts.append(self.country)
        if self.region:
            parts.append(self.region)
        if self.city:
            parts.append(self.city)
        if self.street:
            parts.append(self.street)
        if self.building:
            parts.append(f"д. {self.building}")
        
        return ", ".join(parts) if parts else "Адрес не указан"


    # Связь с таблицей заказов
    orders: Mapped[List['Order']] = relationship(
        back_populates='customer',
        cascade='all, delete-orphan'
    )


class Order(Base, TimestampMixin):
    '''Модель заказа покупателя'''
    __tablename__ = 'orders'

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey('customers.id', ondelete='RESTRICT')
        )
    order_num: Mapped[str] = mapped_column(String(50), unique=True)
    total_price: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    status: Mapped[OrderStatus] = mapped_column(String(50), 
                                                default=OrderStatus.CREATED)
    
    # Связь с таблицей покупателей и содержимим заказа
    customer: Mapped['Customer'] = relationship(back_populates='orders')
    items: Mapped[List['OrderItem']] = relationship(
        back_populates='order',
        cascade='all, delete-orphan'
        )
    
    # Проверка корректности значений
    __table_args__ = (
        CheckConstraint('total_price > 0', name='chk_total_price_positive'),
        Index('idx_orders_customer_id', 'customer_id')
    )



class OrderItem(Base, TimestampMixin):
    '''Модель для содержимого заказа покупателя'''
    __tablename__ = 'order_items'

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey('orders.id', ondelete='CASCADE')
        )
    product_id: Mapped[int] = mapped_column(
        ForeignKey('products.id', ondelete='RESTRICT')
        )
    quantity: Mapped[int] = mapped_column()
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    subtotal: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))

    # Связь с таблицей заказов и товаров
    order: Mapped['Order'] = relationship(back_populates='items')
    product: Mapped['Product'] = relationship(back_populates='order_items')

    # Проверка корректности значений
    __table_args__ = (
        CheckConstraint('quantity > 0', name='chk_quantity_positive'),
        CheckConstraint('unit_price > 0', name='chk_unit_price_positive'),
        Index('idx_order_items_order_id', 'order_id'),
        Index('idx_order_items_product_id', 'product_id'),
    )
