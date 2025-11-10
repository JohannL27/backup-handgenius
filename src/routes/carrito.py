from flask import Blueprint, render_template, session, request, redirect, url_for, flash, current_app
from datetime import datetime

# Blueprint del carrito
carrito_bp = Blueprint('carrito_bp', __name__, template_folder="../templates/navbar")

# -----------------------------
# Agregar producto al carrito (mantiene funcionalidad original)
# -----------------------------
@carrito_bp.route('/carrito/agregar/<int:id_producto>', methods=['POST'])
def agregar(id_producto):
    cantidad = int(request.form.get('cantidad', 1))

    if 'carrito' not in session:
        session['carrito'] = {}

    carrito = session['carrito']
    carrito[str(id_producto)] = carrito.get(str(id_producto), 0) + cantidad
    session['carrito'] = carrito

    flash("Producto agregado al carrito", "success")
    return redirect(url_for('carrito_bp.ver'))


# -----------------------------
# Ver carrito (muestra personalizaciones)
# -----------------------------
@carrito_bp.route('/carrito')
def ver():
    productos_detalle = []
    total = 0.0

    try:
        cur = current_app.db.connection.cursor()
        cur.execute("""
            SELECT 
                dp.id_detalle,
                dp.id_producto,
                p.nombre,
                p.precio,
                p.imagen,
                dp.cantidad,
                dp.precio_total AS subtotal,
                dp.texto_personalizado,
                dp.imagen_personalizada AS boceto,
                dp.plantilla_seleccionada AS plantilla,
                dp.formulario_seleccionado AS formulario
            FROM detalle_pedido dp
            JOIN productos p ON dp.id_producto = p.id_producto
            ORDER BY dp.id_detalle DESC
            LIMIT 10
        """)
        rows = cur.fetchall()
        cur.close()

        productos_detalle = [
            {
                'id_detalle': r[0],
                'id_producto': r[1],
                'nombre': r[2],
                'precio': float(r[3]),
                'imagen': r[4],
                'cantidad': r[5],
                'subtotal': float(r[6]),
                'texto': r[7],
                'boceto': r[8],
                'plantilla': r[9],
                'formulario': r[10]
            }
            for r in rows
        ]

        total = sum(item['subtotal'] for item in productos_detalle)

    except Exception as e:
        print(f"❌ Error al cargar carrito: {e}")
        flash("Error al cargar el carrito", "danger")

    return render_template('navbar/carrito.html', productos=productos_detalle, total=total)


# -----------------------------
# Eliminar producto del carrito
# -----------------------------
@carrito_bp.route('/carrito/eliminar/<int:id_detalle>', methods=['POST'])
def eliminar(id_detalle):
    try:
        cur = current_app.db.connection.cursor()
        cur.execute("DELETE FROM detalle_pedido WHERE id_detalle = %s", (id_detalle,))
        current_app.db.connection.commit()
        cur.close()
        flash("Producto eliminado del carrito", "info")
    except Exception as e:
        print(f"❌ Error al eliminar producto: {e}")
        flash("No se pudo eliminar el producto", "danger")

    return redirect(url_for('carrito_bp.ver'))


# -----------------------------
# Vaciar todo el carrito
# -----------------------------
@carrito_bp.route('/carrito/vaciar', methods=['POST'])
def vaciar():
    try:
        cur = current_app.db.connection.cursor()
        cur.execute("DELETE FROM detalle_pedido")
        current_app.db.connection.commit()
        cur.close()
        flash("Carrito vaciado correctamente", "info")
    except Exception as e:
        print(f"❌ Error al vaciar carrito: {e}")
        flash("No se pudo vaciar el carrito", "danger")

    return redirect(url_for('carrito_bp.ver'))


# -----------------------------
# Checkout / Crear pedido (mantiene original)
# -----------------------------
@carrito_bp.route('/carrito/checkout', methods=['POST'])
def checkout():
    if 'user_id' not in session or 'carrito' not in session:
        flash("Debe iniciar sesión y agregar productos al carrito", "danger")
        return redirect(url_for('productos_bp.productos'))

    carrito = session['carrito']
    user_id = session['user_id']
    fecha_pedido = datetime.now()

    try:
        cur = current_app.db.connection.cursor()

        # Crear pedido
        cur.execute("""
            INSERT INTO pedidos (id_usuario, fecha_pedido, estado)
            VALUES (%s, %s, %s)
        """, (user_id, fecha_pedido, 'pendiente'))
        id_pedido = cur.lastrowid

        # Insertar detalle del pedido
        for id_prod, cantidad in carrito.items():
            cur.execute("SELECT precio FROM productos WHERE id_producto=%s", (id_prod,))
            precio = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO detalle_pedido (id_pedido, id_producto, cantidad, precio_total)
                VALUES (%s, %s, %s, %s)
            """, (id_pedido, id_prod, cantidad, precio * cantidad))

        current_app.db.connection.commit()
        cur.close()

        session.pop('carrito', None)
        flash("Pedido realizado con éxito", "success")
    except Exception as e:
        print(f"❌ Error al realizar checkout: {e}")
        flash("Error al procesar el pedido", "danger")

    return redirect(url_for('productos_bp.productos'))
