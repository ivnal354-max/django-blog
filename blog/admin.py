from django.contrib import admin
from .models import Category, Tag, Article, MediaFile, Comment, Rating

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}

@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}

admin.site.register(Article)
admin.site.register(MediaFile)
admin.site.register(Comment)
admin.site.register(Rating)
