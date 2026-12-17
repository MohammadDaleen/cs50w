# network/serializers.py
from django.contrib.auth import get_user_model
from django.templatetags.static import static
from rest_framework import serializers
from rest_framework.authtoken.models import Token

from .models import Attachment, Content, Doc, Resource


# Serializer for the register information
class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ["id", "username", "password", "email"]
        extra_kwargs = {"password": {"write_only": True}}

    # Implement create(), it's used when calling serializer.save()
    def create(self, validated_data):
        user = get_user_model().objects.create_user(
            validated_data["username"],
            validated_data["email"],
            validated_data["password"],
        )
        # Create a token for the newly created user
        token, isCreated = Token.objects.get_or_create(user=user)
        return user, token


# Serializer for the user information
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ["id", "username", "email"]

    # Implement create(), it's used when calling serializer.save()
    def create(self, validated_data):
        user = get_user_model().objects.create_user(
            validated_data["username"],
            validated_data["email"],
            validated_data["password"],
        )
        # Create a token for the newly created user
        token, isCreated = Token.objects.get_or_create(user=user)
        return user, token


# Serializer for the document information
class DocSerializer(serializers.ModelSerializer):
    # Add a field to hold the content node count
    content_node_count = serializers.SerializerMethodField()

    class Meta:
        model = Doc
        # Fields to be returned by the serializer
        fields = [
            "id",
            "name",
            "description",
            "author",
            "timestamp",
            "root_content_node_id",
            "content_node_count",  # Add the new field to the list
        ]
        read_only_fields = ["owner", "timestamp", "root_content_node_id"]

    def get_content_node_count(self, obj):
        """
        Returns the total number of content nodes for the document.
        'obj' is the Doc instance.
        'content_nodes' is the related_name from Content.document in models.py
        """
        return obj.content_nodes.count()

    def create(self, validated_data):
        # Extract the user from the context
        user = self.context["request"].user
        # Create the Doc instance without root_content_node (null initially)
        doc = Doc.objects.create(**validated_data)

        # Create the root Content node
        root_content = Content.objects.create(
            name=validated_data["name"],  # Use the doc's name or a default
            document=doc,  # Link to the created Doc
            author=user,  # Set the author to the authenticated user
            level=0,  # Root node has level 0
            parent=None,  # Root node has no parent
            file=None,
            html_content="",
        )

        # Update the Doc instance to link the root Content node
        doc.root_content_node = root_content
        doc.save()

        return doc


class ContentSerializer(serializers.ModelSerializer):
    html_content = serializers.CharField(required=False, allow_blank=True)
    file = serializers.FileField(
        write_only=True, required=False, allow_null=True, allow_empty_file=True
    )

    class Meta:
        model = Content
        fields = [
            "id",
            "name",
            "file",
            "html_content",
            "parent",
            "order",
            "document",
            "level",
            "author",
            "timestamp",
        ]
        read_only_fields = ["author", "timestamp"]

    @staticmethod
    def _pop_file_into_html_content(validated_data):
        uploaded_file = validated_data.pop("file", None)
        if uploaded_file is not None and "html_content" not in validated_data:
            if hasattr(uploaded_file, "seek"):
                uploaded_file.seek(0)
            raw = uploaded_file.read()
            if isinstance(raw, (bytes, bytearray)):
                try:
                    validated_data["html_content"] = raw.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise serializers.ValidationError(
                        {"file": "Uploaded HTML file must be valid UTF-8 text."}
                    ) from exc
            else:
                validated_data["html_content"] = str(raw)
        return validated_data

    def create(self, validated_data):
        self._pop_file_into_html_content(validated_data)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        self._pop_file_into_html_content(validated_data)
        return super().update(instance, validated_data)


class ContentTreeSerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()
    file = serializers.SerializerMethodField()

    class Meta:
        model = Content
        fields = [
            "id",
            "name",
            "file",
            "html_content",
            "parent",
            "order",
            "document",
            "level",
            "author",
            "timestamp",
            "children",
        ]

    def get_file(self, obj):
        return None

    def get_children(self, obj):
        # Recursively get children for tree structure
        children = obj.children.all().order_by("order")
        return ContentTreeSerializer(children, many=True, context=self.context).data


class ResourceSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Resource
        fields = [
            "id",
            "name",
            "file_url",
            "type",
            "description",
            "order",
            "is_active",
            "created_at",
        ]

    def get_file_url(self, obj):
        static_url = static(f"authoring_tool/resources/{obj.name}")
        request = self.context.get("request")
        if request:
            return request.build_absolute_uri(static_url)
        return static_url


class AttachmentSerializer(serializers.ModelSerializer):
    # Use a method field to return the full URL of the file
    file_url = serializers.SerializerMethodField()
    # Make the file field write-only, as we don't need to send it back
    file = serializers.FileField(write_only=True)

    class Meta:
        model = Attachment
        fields = [
            "id",
            "content",
            "name",
            "file",
            "file_url",
            "type",
            "uploaded_at",
        ]
        # The content ID will be provided via the URL, not the request body
        read_only_fields = ["content"]

    def get_file_url(self, obj):
        request = self.context.get("request")
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None
