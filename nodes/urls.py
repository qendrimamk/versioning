from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("editor/", views.document_list, name="document_list"),
    path("editor/unit/<int:unit_id>/", views.document_tree, name="document_tree"),
    path("editor/unit/<int:unit_id>/start-new-version/", views.start_new_version, name="start_new_version"),
    path("editor/unit/<int:unit_id>/publish/", views.publish_version, name="publish_version"),
    path("editor/unit/<int:unit_id>/version/<int:version_id>/delete/", views.delete_version, name="delete_version"),
    path("units/<int:unit_id>/", views.unit_learn, name="unit_learn"),
    path("units/<int:unit_id>/<int:step_index>/", views.unit_step, name="unit_step"),
    path("api/nodes/<int:node_id>/", views.api_node_detail, name="api_node_detail"),
    path("api/nodes/add/", views.api_node_add, name="api_node_add"),
    path("api/nodes/<int:node_id>/soft-delete/", views.api_node_soft_delete, name="api_node_soft_delete"),
    path("api/units/<int:unit_id>/reorder/", views.api_node_reorder, name="api_node_reorder"),
]
