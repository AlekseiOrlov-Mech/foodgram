from django.contrib.auth.models import AbstractUser
from django.db import models

UNIT_CHOICES = [
    ('g', 'грамм'),
    ('kg', 'килограмм'),
    ('ml', 'миллилитр'),
    ('l', 'литр'),
    ('pcs', 'штук'),
]


class CustomUser(AbstractUser):
    email = models.EmailField(unique=True,
                              verbose_name='электронная почта')
    avatar = models.ImageField(
        upload_to='CustomUser/avatars',
        blank=True,
        null=True,
        verbose_name='аватар пользователя'
    )
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'


class Tag(models.Model):
    name = models.CharField(max_length=200,
                            verbose_name='имя тега')
    slug = models.SlugField(max_length=200,
                            verbose_name='содержание тега')

    class Meta:
        verbose_name = "Тег"
        verbose_name_plural = "Теги"


class Ingredient(models.Model):
    name = models.CharField(max_length=100, unique=True,
                            verbose_name='наименование')
    measurement_unit = models.CharField(
        max_length=10,
        choices=UNIT_CHOICES,
        verbose_name='единица измерения')

    class Meta:
        verbose_name = "Ингредиент"
        verbose_name_plural = "Ингредиенты"


class Recipe(models.Model):
    author = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, related_name='recipes',
        verbose_name='автор')
    name = models.CharField(max_length=200, verbose_name='название')
    image = models.ImageField(upload_to='Recipe/images',
                              verbose_name='картинка')
    text = models.TextField(verbose_name='описание')
    ingredients = models.ManyToManyField(
        Ingredient,
        through='RecipeIngredient',
        related_name='recipes',
        verbose_name='ингридиенты')
    tags = models.ManyToManyField(Tag,
                                  related_name='recipes',
                                  verbose_name='теги')
    cooking_time = models.PositiveIntegerField(
        default=30,
        help_text='Укажите время в минутах (целое число)',
        verbose_name='время приготовления'
    )

    class Meta:
        verbose_name = "Рецепт"
        verbose_name_plural = "Рецепты"


class RecipeIngredient(models.Model):
    recipe = models.ForeignKey(
        Recipe, on_delete=models.CASCADE,
        verbose_name='рецепт')
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.CASCADE,
        verbose_name='ингредиент')
    amount = models.IntegerField(
        verbose_name='количество')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['recipe', 'ingredient'],
                name='unique_recipe_ingredient'
            )
        ]
        verbose_name = "Ингредиент в рецепте"
        verbose_name_plural = "Ингредиенты в рецепте"

    def __str__(self):
        return f"{self.amount} {self.ingredient.measurement_unit} \
            {self.ingredient.name}"


class Subscription(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='subscriptions',
        verbose_name='подписчик'
    )
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='subscribers',
        verbose_name='автор'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'author'],
                name='unique_subscription'
            )
        ]
        verbose_name = "Подписка"
        verbose_name_plural = "Подписки"

    def __str__(self):
        return f"{self.user} подписан на {self.author}"


class FavoriteRecipe(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='recipe_subsribers',
        verbose_name='пользователь'
    )
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name='favorite_recipes',
        verbose_name='рецепт'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'recipe'],
                name='unique_favorite'
            )
        ]
        verbose_name = "Избранный рецепт"
        verbose_name_plural = "Избранные рецепты"

    def __str__(self):
        return f"{self.user} добавил в избранное {self.recipe}"


class ShoppingCart(models.Model):
    user = models.ForeignKey(CustomUser,
                             verbose_name="Список покупок",
                             on_delete=models.CASCADE)
    recipe = models.ForeignKey(Recipe,
                               verbose_name='Рецепт',
                               on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'recipe'],
                                    name='unique_cart_recipe')
        ]
        verbose_name = "Список покупок"
        verbose_name_plural = "Списки покупок"

    def __str__(self):
        return self.name
