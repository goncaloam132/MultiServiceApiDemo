from django.db import models

class Region(models.Model):
    region_name = models.CharField(max_length=50, unique=True)

    class Meta:
        db_table = "regions"

    def __str__(self):
        return self.region_name

class State(models.Model):
    state_name = models.CharField(max_length=50, unique=True)
    region = models.ForeignKey(Region, related_name="states", on_delete=models.CASCADE)

    class Meta:
        db_table = "states"

    def __str__(self):
        return self.state_name

class City(models.Model):
    city_name = models.CharField(max_length=50)
    state = models.ForeignKey(State, related_name="cities", on_delete=models.CASCADE)
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        unique_together = ("city_name", "state")
        db_table = "cities"

    def __str__(self):
        return f"{self.city_name}, {self.state.state_name}"

class Customer(models.Model):
    customer_id = models.CharField(max_length=20, unique=True)
    customer_name = models.CharField(max_length=100)
    segment = models.CharField(max_length=50)

    class Meta:
        db_table = "customers"

    def __str__(self):
        return self.customer_name

class Product(models.Model):
    product_id = models.CharField(max_length=20, unique=True)
    category = models.CharField(max_length=50)
    sub_category = models.CharField(max_length=50)
    product_name = models.CharField(max_length=255)

    class Meta:
        db_table = "products"

    def __str__(self):
        return self.product_name

class Order(models.Model):
    order_id = models.CharField(max_length=20)
    order_date = models.DateField()
    ship_date = models.DateField()
    ship_mode = models.CharField(max_length=50)
    customer = models.ForeignKey(Customer, related_name="orders", on_delete=models.CASCADE)
    city = models.ForeignKey(City, related_name="orders", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name="orders", on_delete=models.CASCADE)
    returned = models.CharField(max_length=10, null=True, blank=True)
    sales = models.FloatField()
    quantity = models.IntegerField()
    discount = models.FloatField()
    profit = models.FloatField()

    class Meta:
        unique_together = ("order_id", "product")
        db_table = "orders"

    def __str__(self):
        return f"Order {self.order_id}"
