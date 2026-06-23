from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('knowledge', '0004_rename_treatments_en_name_is_active_idx_treatments_en_name_fb6425_idx_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='KnowledgeDocument',
            fields=[
                ('doc_id', models.BigAutoField(primary_key=True, serialize=False)),
                ('title', models.CharField(max_length=255)),
                ('source_label', models.CharField(blank=True, default='', max_length=255)),
                ('file_size', models.IntegerField(default=0)),
                ('chunk_count', models.IntegerField(default=0)),
                ('uploaded_by', models.BigIntegerField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('is_active', models.BooleanField(db_index=True, default=True)),
            ],
            options={'db_table': 'knowledge_documents', 'ordering': ['-created_at']},
        ),
        migrations.CreateModel(
            name='KnowledgeChunk',
            fields=[
                ('chunk_id', models.BigAutoField(primary_key=True, serialize=False)),
                ('document', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='chunks',
                    to='knowledge.knowledgedocument',
                )),
                ('text', models.TextField()),
                ('page_num', models.IntegerField(default=0)),
                ('chunk_index', models.IntegerField(default=0)),
            ],
            options={'db_table': 'knowledge_chunks', 'ordering': ['document', 'page_num', 'chunk_index']},
        ),
    ]
