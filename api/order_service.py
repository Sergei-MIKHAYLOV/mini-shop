from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from decimal import Decimal
from db.database import get_db
from db.models import Order, Product, OrderItem

router = APIRouter(prefix='/orders', tags=['Order Items'])


@router.post('/{order_id}/items')
async def add_item_to_order(order_id: int,
                      product_id: int,
                      quantity: int,
                      db: AsyncSession = Depends(get_db)):
    
    if quantity == 0:
        raise HTTPException(400, "Количество не может быть равно нулю")

    # Проверка наличия номера заказа в БД
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    if not order or order.status == 'canceled':
        raise HTTPException(404, 'Заказ не найден')

    # Проверка наличия товара в БД
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(404, 'Такого товара не существует')
    if product.quantity < quantity:
        raise HTTPException(400, f'Недостаточно товара. Доступно: {product.quantity} шт.')


    # Поиск позиции в заказе
    stmt = select(OrderItem).where(
        OrderItem.order_id == order_id,
        OrderItem.product_id == product_id
    )
    result = await db.execute(stmt)
    item = result.scalar_one_or_none()
    unit_price = Decimal(str(product.price))
    delete_item = False
    message = 'Товар успешно добавлен'

    # Изменение количества товари или добавление нового
    if item:
        message = 'Количество товара изменено'
        # Если удаляемое количество превышает кол-во в заказе, делаем кол-во == кол-во из заказа
        if (quantity < 0) and (item.quantity <= abs(quantity)):
            message = f'Позиция будет полностью удалена ({item.quantity} шт.)'
            quantity = -item.quantity
            delete_item = True
        # Пересчитвываем остатки + стоимость 
        old_subtotal = item.subtotal
        item.quantity += quantity
        product.quantity -= quantity
        item.subtotal = item.quantity * unit_price
        order.total_price = order.total_price - old_subtotal + item.subtotal
        # Удаляем из БД
        if delete_item:
            await db.delete(item)
            await db.flush()
            message = 'Позиция удалена из заказа'
    else:
        if (quantity < 0):
            raise HTTPException(400, 'Товар отсутствует в заказе')        
        new_subtotal = unit_price * quantity
        item = OrderItem(
            order_id = order_id,
            product_id = product_id,
            quantity = quantity,
            unit_price = unit_price,
            subtotal = unit_price * quantity
        )
        
        db.add(item)
        await db.flush()

        product.quantity -= item.quantity
        
        if order.total_price is None:
            order.total_price = Decimal('0.00')
        order.total_price = order.total_price + new_subtotal
        

    await db.commit()

    return {'message': message,
            'order_id': order_id,
            'product_id': product_id,
            'quantity': 0 if delete_item else item.quantity
            }