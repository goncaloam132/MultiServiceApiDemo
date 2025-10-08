from django.urls import path
from .views.file_views import FileUploadChunksView,FileUploadView
from .views.users import GetAllUsers
from .views.xpath_views import QueryXMLView

urlpatterns = [
    # path('upload-file/', FileUploadView.as_view(), name='upload-file'),

    path('upload-file-by-chunks/', FileUploadChunksView.as_view(), name='upload-file-by-chunks'),
    path("query-xml/", QueryXMLView.as_view(), name="query-xml"),
    path('users/', GetAllUsers.as_view(), name='users'),
    path('upload-file/', FileUploadView.as_view(), name='upload-file')

]