from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .cms import ensure_default_pages, record_menu_revision, record_page_revision, restore_revision
from .forms import NavigationItemFormSet, NavigationMenuForm, WebsitePageForm, WebsiteSectionFormSet
from .models import CMSRevision, NavigationItem, NavigationMenu, WebsitePage
from .permissions import auth_role_required, module_permission_required


def _duplicate_slug(model, base_slug):
    candidate = f"{base_slug}-copy"
    index = 2
    while model.objects.filter(slug=candidate).exists():
        candidate = f"{base_slug}-copy-{index}"
        index += 1
    return candidate


def _scope_menu_item_formset(formset, menu=None):
    menu_items = menu.items.all() if menu and menu.pk else NavigationItem.objects.none()
    for form in formset.forms:
        if "parent" in form.fields:
            queryset = menu_items
            if form.instance.pk:
                queryset = queryset.exclude(pk=form.instance.pk)
            form.fields["parent"].queryset = queryset
    if hasattr(formset, "empty_form") and "parent" in formset.empty_form.fields:
        formset.empty_form.fields["parent"].queryset = menu_items


@module_permission_required("website_builder")
@auth_role_required("admin")
def page_list(request):
    ensure_default_pages()
    query = request.GET.get("q", "").strip()
    page_type = request.GET.get("page_type", "")
    status = request.GET.get("status", "")
    items = WebsitePage.objects.prefetch_related("sections").all()
    if query:
        items = items.filter(Q(name__icontains=query) | Q(title__icontains=query) | Q(slug__icontains=query))
    if page_type:
        items = items.filter(page_type=page_type)
    if status:
        items = items.filter(status=status)
    return render(
        request,
        "dashboard/cms/pages_list.html",
        {
            "items": items,
            "page_type": page_type,
            "status_filter": status,
        },
    )


@module_permission_required("website_builder")
@auth_role_required("admin")
def page_create(request):
    page = WebsitePage()
    form = WebsitePageForm(request.POST or None, request.FILES or None, instance=page)
    formset = WebsiteSectionFormSet(request.POST or None, request.FILES or None, instance=page, prefix="sections")
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        page = form.save()
        formset.instance = page
        formset.save()
        record_page_revision(page, request.user, "Page created")
        messages.success(request, "Website page created.")
        return redirect("studio:cms_page_edit", pk=page.pk)
    return render(
        request,
        "dashboard/cms/page_form.html",
        {"form": form, "formset": formset, "page": None, "title": "Create Website Page"},
    )


@module_permission_required("website_builder")
@auth_role_required("admin")
def page_edit(request, pk):
    page = get_object_or_404(WebsitePage, pk=pk)
    form = WebsitePageForm(request.POST or None, request.FILES or None, instance=page)
    formset = WebsiteSectionFormSet(request.POST or None, request.FILES or None, instance=page, prefix="sections")
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        page = form.save()
        formset.instance = page
        formset.save()
        record_page_revision(page, request.user, "Page updated")
        messages.success(request, "Website page updated.")
        return redirect("studio:cms_page_edit", pk=page.pk)
    return render(
        request,
        "dashboard/cms/page_form.html",
        {"form": form, "formset": formset, "page": page, "title": "Edit Website Page"},
    )


@module_permission_required("website_builder")
@auth_role_required("admin")
def page_duplicate(request, pk):
    page = get_object_or_404(WebsitePage.objects.prefetch_related("sections"), pk=pk)
    duplicate = WebsitePage.objects.create(
        page_type="custom" if page.page_type == "system" else page.page_type,
        name=f"{page.name} Copy",
        title=page.title,
        slug=_duplicate_slug(WebsitePage, page.slug or "page"),
        banner_title=page.banner_title,
        banner_subtitle=page.banner_subtitle,
        banner_image=page.banner_image,
        banner_image_url=page.banner_image_url,
        seo_title=page.seo_title,
        seo_description=page.seo_description,
        status="draft",
        is_active=False,
        show_banner=page.show_banner,
        show_in_header=False,
        show_in_footer=False,
        custom_css=page.custom_css,
        custom_js=page.custom_js,
        notes=page.notes,
        sort_order=page.sort_order,
    )
    for section in page.sections.all():
        section.pk = None
        section.page = duplicate
        section.status = "draft"
        section.published_at = None
        section.save()
    record_page_revision(duplicate, request.user, "Page duplicated")
    messages.success(request, "Page duplicated as a new draft.")
    return redirect("studio:cms_page_edit", pk=duplicate.pk)


@module_permission_required("website_builder")
@auth_role_required("admin")
def page_delete(request, pk):
    page = get_object_or_404(WebsitePage, pk=pk)
    if page.system_key:
        messages.error(request, "System pages cannot be deleted. Use draft, hide, or unpublish instead.")
        return redirect("studio:cms_page_list")
    if request.method == "POST":
        page.delete()
        messages.success(request, "Page deleted.")
    return redirect("studio:cms_page_list")


@module_permission_required("website_builder")
@auth_role_required("admin")
def page_action(request, pk, action):
    page = get_object_or_404(WebsitePage, pk=pk)
    action_map = {
        "draft": ("draft", True, "Page moved to draft."),
        "preview": ("preview", True, "Page moved to preview mode."),
        "publish": ("published", True, "Page published."),
        "unpublish": ("unpublished", True, "Page unpublished."),
        "hide": (page.status, False, "Page hidden."),
        "show": (page.status, True, "Page made visible."),
    }
    if action not in action_map:
        messages.error(request, "Unsupported page action.")
        return redirect("studio:cms_page_list")
    status, is_active, message = action_map[action]
    page.status = status
    page.is_active = is_active
    if status == "published":
        page.published_at = timezone.now()
    page.save()
    record_page_revision(page, request.user, f"Page action: {action}")
    messages.success(request, message)
    return redirect("studio:cms_page_list")


@module_permission_required("website_builder")
@auth_role_required("admin")
def menu_list(request):
    items = NavigationMenu.objects.prefetch_related("items").all()
    return render(request, "dashboard/cms/menus_list.html", {"items": items})


@module_permission_required("website_builder")
@auth_role_required("admin")
def menu_create(request):
    menu = NavigationMenu()
    form = NavigationMenuForm(request.POST or None, instance=menu)
    formset = NavigationItemFormSet(request.POST or None, instance=menu, prefix="items")
    _scope_menu_item_formset(formset, menu)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        menu = form.save()
        formset.instance = menu
        formset.save()
        record_menu_revision(menu, request.user, "Menu created")
        messages.success(request, "Menu created.")
        return redirect("studio:cms_menu_edit", pk=menu.pk)
    return render(
        request,
        "dashboard/cms/menu_form.html",
        {"form": form, "formset": formset, "menu": None, "title": "Create Navigation Menu"},
    )


@module_permission_required("website_builder")
@auth_role_required("admin")
def menu_edit(request, pk):
    menu = get_object_or_404(NavigationMenu, pk=pk)
    form = NavigationMenuForm(request.POST or None, instance=menu)
    formset = NavigationItemFormSet(request.POST or None, instance=menu, prefix="items")
    _scope_menu_item_formset(formset, menu)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        menu = form.save()
        formset.instance = menu
        formset.save()
        record_menu_revision(menu, request.user, "Menu updated")
        messages.success(request, "Menu updated.")
        return redirect("studio:cms_menu_edit", pk=menu.pk)
    return render(
        request,
        "dashboard/cms/menu_form.html",
        {"form": form, "formset": formset, "menu": menu, "title": "Edit Navigation Menu"},
    )


@module_permission_required("website_builder")
@auth_role_required("admin")
def menu_duplicate(request, pk):
    menu = get_object_or_404(NavigationMenu.objects.prefetch_related("items"), pk=pk)
    duplicate = NavigationMenu.objects.create(
        name=f"{menu.name} Copy",
        slug=_duplicate_slug(NavigationMenu, menu.slug or "menu"),
        location=menu.location,
        description=menu.description,
        is_active=False,
    )
    created_items = {}
    for item in menu.items.order_by("sort_order", "created_at"):
        duplicate_item = NavigationItem.objects.create(
            menu=duplicate,
            page=item.page,
            label=item.label,
            url=item.url,
            named_url=item.named_url,
            icon=item.icon,
            sort_order=item.sort_order,
            is_active=item.is_active,
            open_in_new_tab=item.open_in_new_tab,
        )
        created_items[item.pk] = duplicate_item
    for item in menu.items.order_by("sort_order", "created_at"):
        if item.parent_id and item.pk in created_items and item.parent_id in created_items:
            duplicate_item = created_items[item.pk]
            duplicate_item.parent = created_items[item.parent_id]
            duplicate_item.save(update_fields=["parent", "updated_at"])
    record_menu_revision(duplicate, request.user, "Menu duplicated")
    messages.success(request, "Menu duplicated as a draft-ready copy.")
    return redirect("studio:cms_menu_edit", pk=duplicate.pk)


@module_permission_required("website_builder")
@auth_role_required("admin")
def menu_delete(request, pk):
    menu = get_object_or_404(NavigationMenu, pk=pk)
    if request.method == "POST":
        menu.delete()
        messages.success(request, "Menu deleted.")
    return redirect("studio:cms_menu_list")


@module_permission_required("website_builder")
@auth_role_required("admin")
def revision_list(request):
    items = CMSRevision.objects.select_related("page", "menu", "settings", "created_by").all()
    return render(request, "dashboard/cms/revisions_list.html", {"items": items})


@module_permission_required("website_builder")
@auth_role_required("admin")
def revision_restore(request, pk):
    revision = get_object_or_404(CMSRevision, pk=pk)
    if request.method == "POST":
        restore_revision(revision)
        messages.success(request, "Revision restored.")
    return redirect("studio:cms_revision_list")
