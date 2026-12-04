from django.urls import path

from .views import budgets, items, pages

urlpatterns = [
    path("", pages.dashboard, name="dashboard"),
    path("requirements/tree/", pages.requirements_tree, name="req-tree"),
    path("parts/bom/", pages.bom, name="bom"),
    path("interfaces/n2/", pages.n2, name="n2"),
    path("risks/grid/", pages.risk_grid, name="risk-grid"),
    path("budgets/", budgets.budgets, name="budgets"),
    path("calculators/", budgets.calculators, name="calculators"),
    path("operator/", items.operator_view, name="operator"),
    path("links/<int:link_id>/remove/", items.link_remove_view, name="link-remove"),
    path("<slug:slug>/", items.list_view, name="list"),
    path("<slug:slug>/new/", items.create_view, name="create"),
    path("<slug:slug>/<int:pk>/", items.detail_view, name="detail"),
    path("<slug:slug>/<int:pk>/edit/", items.edit_view, name="edit"),
    path("<slug:slug>/<int:pk>/delete/", items.delete_view, name="delete"),
    path("<slug:slug>/<int:pk>/links/", items.link_add_view, name="link-add"),
    path("<slug:slug>/<int:pk>/evidence/", items.evidence_add_view, name="evidence-add"),
]
