from django.urls import path

from . import views

urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("home/", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("signup/", views.signup_view, name="signup"),
    path("menu/", views.menu_list, name="menu_list"),
    path("menu/<int:pk>/", views.dish_detail, name="dish_detail"),
    path("reserve/", views.booking_create, name="booking_create"),
    path("my-reservations/", views.my_bookings, name="my_bookings"),
    path("my-reservations/<int:pk>/cancel/", views.booking_cancel, name="booking_cancel"),
    # Extra B: Pre-order cart & orders
    path("cart/", views.cart_view, name="cart_view"),
    path("cart/add/<int:pk>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:pk>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:pk>/", views.cart_remove, name="cart_remove"),
    path("orders/place/", views.order_place, name="order_place"),
    path("my-orders/", views.my_orders, name="my_orders"),
    # Extra E: Staff dashboard
    path("dashboard/", views.staff_dashboard, name="staff_dashboard"),
]
