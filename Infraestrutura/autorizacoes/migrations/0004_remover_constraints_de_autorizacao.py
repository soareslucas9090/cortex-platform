from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('autorizacoes', '0003_autorizacao_autorizacao_alvo_xor_and_more'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='autorizacao',
            name='autorizacao_alvo_xor',
        ),
        migrations.RemoveConstraint(
            model_name='autorizacao',
            name='autorizacao_periodo_valido',
        ),
        migrations.RemoveConstraint(
            model_name='autorizacao',
            name='autorizacao_revogacao_consistente',
        ),
    ]
