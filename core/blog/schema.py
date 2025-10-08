import graphene
from graphene_django.types import DjangoObjectType
from .models import Region, State, City, Customer, Product, Order

class RegionType(DjangoObjectType):
    class Meta:
        model = Region

class StateType(DjangoObjectType):
    class Meta:
        model = State

class CityType(DjangoObjectType):
    class Meta:
        model = City
        fields = "__all__"

class CustomerType(DjangoObjectType):
    class Meta:
        model = Customer

class ProductType(DjangoObjectType):
    class Meta:
        model = Product

class OrderType(DjangoObjectType):
    class Meta:
        model = Order

class Query(graphene.ObjectType):
    all_regions = graphene.List(RegionType)
    region = graphene.Field(RegionType, id=graphene.Int())

    all_states = graphene.List(StateType)
    state = graphene.Field(StateType, id=graphene.Int())

    #all_cities = graphene.List(CityType)
    city = graphene.Field(CityType, id=graphene.Int())
    cities_by_name = graphene.List(CityType, city_name=graphene.String(required=True))

    all_customers = graphene.List(CustomerType)
    customer = graphene.Field(CustomerType, id=graphene.Int())

    all_products = graphene.List(ProductType)
    product = graphene.Field(ProductType, id=graphene.Int())

    all_orders = graphene.List(OrderType)
    order = graphene.Field(OrderType, id=graphene.Int())

    all_cities = graphene.List(CityType, city_name=graphene.String())

    def resolve_all_regions(self, info, **kwargs):
        return Region.objects.all()

    def resolve_region(self, info, id, **kwargs):
        return Region.objects.get(pk=id)

    def resolve_all_states(self, info, **kwargs):
        return State.objects.all()

    def resolve_state(self, info, id, **kwargs):
        return State.objects.get(pk=id)

    def resolve_all_cities(self, info, city_name=None, **kwargs):
        if city_name:
            return City.objects.filter(city_name__icontains=city_name)
        return City.objects.all()

    def resolve_city(self, info, id, **kwargs):
        return City.objects.get(pk=id)

    def resolve_all_customers(self, info, **kwargs):
        return Customer.objects.all()

    def resolve_customer(self, info, id, **kwargs):
        return Customer.objects.get(pk=id)

    def resolve_all_products(self, info, **kwargs):
        return Product.objects.all()

    def resolve_product(self, info, id, **kwargs):
        return Product.objects.get(pk=id)

    def resolve_all_orders(self, info, **kwargs):
        return Order.objects.all()

    def resolve_order(self, info, id, **kwargs):
        return Order.objects.get(pk=id)
    

class CreateRegion(graphene.Mutation):
    class Arguments:
        region_name = graphene.String(required=True)

    region = graphene.Field(RegionType)

    def mutate(self, info, region_name):
        region = Region(region_name=region_name)
        region.save()
        return CreateRegion(region=region)
    
# Definição da mutação
class UpdateCity(graphene.Mutation):
    class Arguments:
        city_id = graphene.ID(required=True)
        city_name = graphene.String()
        latitude = graphene.Float()
        longitude = graphene.Float()

    city = graphene.Field(CityType)

    @staticmethod
    def mutate(root, info, city_id, city_name=None, latitude=None, longitude=None):
        try:
            city = City.objects.get(pk=city_id)
            if city_name:
                city.city_name = city_name
            if latitude is not None:
                city.latitude = latitude
            if longitude is not None:
                city.longitude = longitude
            city.save()
            return UpdateCity(city=city)
        except City.DoesNotExist:
            raise Exception("City not found")

class Mutation(graphene.ObjectType):
    create_region = CreateRegion.Field()
    update_city = UpdateCity.Field()
    pass
schema = graphene.Schema(query=Query)
