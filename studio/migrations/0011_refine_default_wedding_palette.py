from django.db import migrations, models


NEW_THEME_PALETTE = {
    "primary_color": "#0b1a3a",
    "secondary_color": "#1c1518",
    "accent_color": "#d4af37",
    "background_color": "#fdf6f0",
    "surface_color": "#ffffff",
    "border_color": "#e8d9c8",
    "text_primary_color": "#2b1d23",
    "text_secondary_color": "#7a626c",
    "success_color": "#2f9e6f",
    "warning_color": "#c48a2a",
    "danger_color": "#c94f5c",
    "info_color": "#4c7ec0",
    "link_color": "#c06a8a",
    "hover_color": "#d48aa5",
    "sidebar_color": "#fdf7f3",
    "navbar_color": "#fffaf6",
    "footer_color": "#1a1116",
    "button_color": "#d4af37",
    "button_text_color": "#ffffff",
    "input_background_color": "#ffffff",
    "input_border_color": "#e3d2c9",
    "input_focus_color": "#d4af37",
}

OLD_THEME_PALETTE = {
    "primary_color": "#d88fa7",
    "secondary_color": "#1a1416",
    "accent_color": "#d9b786",
    "background_color": "#fff8f5",
    "surface_color": "#ffffff",
    "border_color": "#e5d7dc",
    "text_primary_color": "#261a1f",
    "text_secondary_color": "#6c5560",
    "success_color": "#2e9d66",
    "warning_color": "#c17a1f",
    "danger_color": "#c6525d",
    "info_color": "#4f7fb8",
    "link_color": "#b45b7b",
    "hover_color": "#c07290",
    "sidebar_color": "#fffaf7",
    "navbar_color": "#fffdfb",
    "footer_color": "#22171d",
    "button_color": "#d88fa7",
    "button_text_color": "#ffffff",
    "input_background_color": "#ffffff",
    "input_border_color": "#dccdd2",
    "input_focus_color": "#d88fa7",
}


def apply_refined_palette(apps, schema_editor):
    WebsiteSetting = apps.get_model("studio", "WebsiteSetting")
    WebsiteSetting.objects.all().update(**NEW_THEME_PALETTE)


def revert_refined_palette(apps, schema_editor):
    WebsiteSetting = apps.get_model("studio", "WebsiteSetting")
    WebsiteSetting.objects.all().update(**OLD_THEME_PALETTE)


class Migration(migrations.Migration):

    dependencies = [
        ("studio", "0010_themepreset_websitesetting_accent_color_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="websitesetting",
            name="accent_color",
            field=models.CharField(default="#d4af37", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="background_color",
            field=models.CharField(default="#fdf6f0", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="border_color",
            field=models.CharField(default="#e8d9c8", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="button_color",
            field=models.CharField(default="#d4af37", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="danger_color",
            field=models.CharField(default="#c94f5c", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="footer_color",
            field=models.CharField(default="#1a1116", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="hover_color",
            field=models.CharField(default="#d48aa5", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="info_color",
            field=models.CharField(default="#4c7ec0", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="input_border_color",
            field=models.CharField(default="#e3d2c9", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="input_focus_color",
            field=models.CharField(default="#d4af37", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="link_color",
            field=models.CharField(default="#c06a8a", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="navbar_color",
            field=models.CharField(default="#fffaf6", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="primary_color",
            field=models.CharField(default="#0b1a3a", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="secondary_color",
            field=models.CharField(default="#1c1518", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="sidebar_color",
            field=models.CharField(default="#fdf7f3", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="success_color",
            field=models.CharField(default="#2f9e6f", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="text_primary_color",
            field=models.CharField(default="#2b1d23", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="text_secondary_color",
            field=models.CharField(default="#7a626c", max_length=20),
        ),
        migrations.AlterField(
            model_name="websitesetting",
            name="warning_color",
            field=models.CharField(default="#c48a2a", max_length=20),
        ),
        migrations.RunPython(apply_refined_palette, revert_refined_palette),
    ]
