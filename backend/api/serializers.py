from decimal import Decimal

from djoser.serializers import UserCreateSerializer
from rest_framework import serializers

from .fields import Base64ImageField
from .models import (CustomUser, FavoriteRecipe, Ingredient, Recipe,
                     RecipeIngredient, ShoppingCart, Subscription, Tag)
from .utils import is_favorited_or_in_shop_cart, save_ingredients


class CustomUserCreateSerializer(UserCreateSerializer):
    first_name = serializers.CharField(required=True, max_length=150)
    last_name = serializers.CharField(required=True, max_length=150)

    class Meta(UserCreateSerializer.Meta):
        model = CustomUser
        fields = ('email', 'id', 'username', 'first_name',
                  'last_name', 'password')


class UserAvatarSerializer(serializers.ModelSerializer):
    avatar = Base64ImageField(required=True, allow_null=True)

    class Meta:
        model = CustomUser
        fields = ['avatar']


class CustomUserSerializer(serializers.ModelSerializer):
    is_subscribed = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id',
                  'username',
                  'email',
                  'is_subscribed',
                  'first_name',
                  'last_name',
                  'avatar']

    def get_is_subscribed(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return Subscription.objects.filter(
            user=request.user,
            author=obj
        ).exists()


class TagSerializer(serializers.ModelSerializer):

    class Meta:
        model = Tag
        fields = '__all__'


class IngredientSerializer(serializers.ModelSerializer):

    class Meta:
        model = Ingredient
        fields = '__all__'


class IngredientItemSerializer(serializers.Serializer):
    id = serializers.PrimaryKeyRelatedField(queryset=Ingredient.objects.all())
    amount = serializers.IntegerField()

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Количество должно быть положительным")
        return value


class IngredientReadSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='ingredient.id')
    name = serializers.CharField(source='ingredient.name')
    measurement_unit = serializers.CharField(
        source='ingredient.measurement_unit')

    class Meta:
        model = RecipeIngredient
        fields = ('id', 'name', 'measurement_unit', 'amount')


class RecipeWriteSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        required=True
    )
    ingredients = serializers.ListField(
        child=serializers.DictField(),
        write_only=True,
        required=True
    )
    image = Base64ImageField(required=True)
    cooking_time = serializers.IntegerField(required=True, min_value=1)

    class Meta:
        model = Recipe
        fields = ['tags', 'ingredients', 'image',
                  'name', 'text', 'cooking_time']
        read_only_fields = ['author']

    def to_representation(self, instance):
        return RecipeReadSerializer(instance, context=self.context).data

    def validate(self, attrs):
        if (self.instance and 'ingredients' not in attrs
                or 'tags' not in attrs):
            raise serializers.ValidationError(
                {"ingredients": "Это поле обязательно при обновлении рецепта."}
            )
        return attrs

    def validate_tags(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Необходимо указать хотя бы один тег")
        tag_ids = [tag.id for tag in attrs]
        if len(tag_ids) != len(set(tag_ids)):
            raise serializers.ValidationError("Теги не должны повторяться")
        return super().validate(attrs)

    def validate_ingredients(self, value):
        """Валидация списка ингредиентов"""
        if not value:
            raise serializers.ValidationError(
                "Необходимо указать хотя бы один ингредиент")
        ingredient_ids = []
        for item in value:
            if not isinstance(item, dict):
                raise serializers.ValidationError(
                    "Каждый ингредиент должен быть объектом")
            if 'id' not in item or 'amount' not in item:
                raise serializers.ValidationError(
                    "Каждый ингредиент должен содержать поля 'id' и 'amount'"
                )
            try:
                ingredient = Ingredient.objects.get(pk=item['id'])  # noqa
            except Ingredient.DoesNotExist:
                raise serializers.ValidationError(
                    f"Ингредиент с id {item['id']} не найден"
                )
            try:
                amount = Decimal(str(item['amount']))
                if amount <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                raise serializers.ValidationError(
                    "Количество должно быть положительным числом"
                )
            ingredient_ids.append(item['id'])
        if len(ingredient_ids) != len(set(ingredient_ids)):
            raise serializers.ValidationError(
                "Ингредиенты не должны повторяться")
        return value

    def create(self, validated_data):
        tags = validated_data.pop('tags')
        ingredients_data = validated_data.pop('ingredients')
        recipe = Recipe.objects.create(**validated_data)
        recipe.tags.set(tags)
        save_ingredients(recipe=recipe,
                         ingredients_data=ingredients_data)
        return recipe

    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        ingredients_data = validated_data.pop('ingredients', None)
        instance = super().update(instance, validated_data)
        instance.tags.set(tags)
        save_ingredients(recipe=instance,
                         ingredients_data=ingredients_data,
                         clear_existing=True)
        return instance


class RecipeReadSerializer(serializers.ModelSerializer):
    author = CustomUserSerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    ingredients = serializers.SerializerMethodField()
    is_favorited = serializers.SerializerMethodField()
    is_in_shopping_cart = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = '__all__'

    def get_ingredients(self, obj):
        recipe_ingredients = obj.recipeingredient_set.all()
        return IngredientReadSerializer(recipe_ingredients, many=True).data

    def get_is_favorited(self, obj):
        return is_favorited_or_in_shop_cart(context=self.context,
                                            model=FavoriteRecipe,
                                            obj=obj)

    def get_is_in_shopping_cart(self, obj):
        return is_favorited_or_in_shop_cart(context=self.context,
                                            model=ShoppingCart,
                                            obj=obj)


class RecipeShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recipe
        fields = ('id', 'name', 'image', 'cooking_time')


class UserSubscriptionSerializer(serializers.ModelSerializer):
    is_subscribed = serializers.BooleanField(read_only=True)
    recipes_count = serializers.IntegerField(read_only=True)
    recipes = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = (
            'id', 'username', 'email', 'first_name', 'last_name',
            'is_subscribed', 'recipes', 'recipes_count', 'avatar'
        )

    def get_recipes(self, obj):
        request = self.context.get('request')
        limit = None
        if request:
            try:
                limit = int(request.query_params.get('recipes_limit', 3))
            except ValueError:
                limit = 3
        recipes = obj.recipes.all()
        if limit is not None:
            recipes = recipes[:limit]
        return RecipeShortSerializer(recipes, many=True).data
