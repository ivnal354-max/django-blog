from django.shortcuts import render

# Create your views here.
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from .models import Article, Category, Tag, Comment, Rating, MediaFile
from core.models import Announcement
from users.models import CustomUser
from .forms import ArticleForm, CommentForm, RatingForm

def notify_subscribers(article):
    if article.status == 'published':
        emails = list(CustomUser.objects.filter(is_subscribed=True).exclude(email='').values_list('email', flat=True))
        if emails:
            send_mail(
                subject=f'Новая статья на блоге: {article.title}',
                message=f'Автор {article.author.username} опубликовал статью "{article.title}".\n\n{article.content[:150]}...',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=emails,
                fail_silently=True,
            )

def article_list(request):
    articles = Article.objects.filter(status='published').order_by('-created_at')
    category_slug = request.GET.get('category')
    tag_slug = request.GET.get('tag')
    if category_slug:
        articles = articles.filter(category__slug=category_slug)
    if tag_slug:
        articles = articles.filter(tags__slug=tag_slug)

    popular_articles = Article.objects.filter(status='published').order_by('-views')[:5]
    categories = Category.objects.all()
    tags = Tag.objects.all()
    announcements = Announcement.objects.filter(is_active=True).order_by('-created_at')[:3]

    return render(request, 'blog/article_list.html', {
        'articles': articles,
        'popular_articles': popular_articles,
        'categories': categories,
        'tags': tags,
        'announcements': announcements,
    })

def article_detail(request, pk):
    article = get_object_or_404(Article, pk=pk)
    article.views += 1
    article.save(update_fields=['views'])

    comments = article.comments.order_by('-created_at')
    comment_form = CommentForm()
    rating_form = RatingForm()

    if request.method == 'POST' and request.user.is_authenticated:
        if 'submit_comment' in request.POST:
            comment_form = CommentForm(request.POST)
            if comment_form.is_valid():
                comment = comment_form.save(commit=False)
                comment.article = article
                comment.author = request.user
                comment.save()
                messages.success(request, 'Комментарий добавлен!')
                return redirect('article_detail', pk=pk)
        elif 'submit_rating' in request.POST:
            rating_form = RatingForm(request.POST)
            if rating_form.is_valid():
                Rating.objects.update_or_create(
                    article=article, user=request.user,
                    defaults={'score': rating_form.cleaned_data['score']}
                )
                messages.success(request, 'Ваша оценка учтена!')
                return redirect('article_detail', pk=pk)

    return render(request, 'blog/article_detail.html', {
        'article': article,
        'comments': comments,
        'comment_form': comment_form,
        'rating_form': rating_form,
    })

@login_required
def article_create(request):
    if request.user.role not in ['author', 'admin'] and not request.user.is_superuser:
        messages.error(request, 'Только авторы и администраторы могут создавать статьи.')
        return redirect('article_list')

    if request.method == 'POST':
        form = ArticleForm(request.POST)
        files = request.FILES.getlist('media_files')
        if form.is_valid():
            article = form.save(commit=False)
            article.author = request.user
            article.save()
            form.save_m2m()
            for f in files:
                m_type = 'video' if f.content_type.startswith('video') else 'image'
                MediaFile.objects.create(article=article, file=f, media_type=m_type)
            notify_subscribers(article)
            messages.success(request, 'Статья успешно создана!')
            return redirect('article_detail', pk=article.pk)
    else:
        form = ArticleForm()
    return render(request, 'blog/article_form.html', {'form': form, 'title': 'Новая статья'})

@login_required
def article_edit(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if request.user != article.author and request.user.role != 'admin' and not request.user.is_superuser:
        messages.error(request, 'Вы можете редактировать только свои статьи.')
        return redirect('article_detail', pk=pk)

    was_draft = (article.status == 'draft')
    if request.method == 'POST':
        form = ArticleForm(request.POST, instance=article)
        files = request.FILES.getlist('media_files')
        if form.is_valid():
            article = form.save()
            for f in files:
                m_type = 'video' if f.content_type.startswith('video') else 'image'
                MediaFile.objects.create(article=article, file=f, media_type=m_type)
            if was_draft and article.status == 'published':
                notify_subscribers(article)
            messages.success(request, 'Статья обновлена!')
            return redirect('article_detail', pk=article.pk)
    else:
        form = ArticleForm(instance=article)
    return render(request, 'blog/article_form.html', {'form': form, 'title': 'Редактировать статью'})

@login_required
def article_delete(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if request.user != article.author and request.user.role != 'admin' and not request.user.is_superuser:
        messages.error(request, 'Нет прав на удаление этой статьи.')
        return redirect('article_detail', pk=pk)
    article.delete()
    messages.success(request, 'Статья удалена.')
    return redirect('article_list')

@login_required
def delete_comment(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if request.user == comment.article.author or request.user.role == 'admin' or request.user.is_superuser:
        article_pk = comment.article.pk
        comment.delete()
        messages.success(request, 'Комментарий удалён.')
        return redirect('article_detail', pk=article_pk)
    messages.error(request, 'Нет прав на удаление комментария.')
    return redirect('article_detail', pk=comment.article.pk)
