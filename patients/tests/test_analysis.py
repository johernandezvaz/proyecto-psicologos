"""Análisis de patrones entre sesiones (patients/analysis)."""
import json
from datetime import date
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from patients.analysis.report import build_report, trend_of
from patients.analysis.text import extract_terms, normalize_term
from patients.models import AccessLog, IgnoredTerm, Note, NoteTerm, Theme
from patients.tests.factories import PASSWORD, make_psychologist, make_record

OPTIONS = {'rango': 'todas', 'vista': 'palabras', 'archivadas': False, 'desde': None, 'hasta': None}

SESSIONS = [
    (date(2026, 10, 6), 'La paciente refiere que no quiere ir a la escuela. Dormía poco y tenía pesadillas.'),
    (date(2026, 10, 13), 'Comenta que discutió con su mamá. No quiere hablar de la escuela. Duerme mal.'),
    (date(2026, 10, 20), 'Su mamá la regaña. Durmió mejor. La escuela va bien con su amiga.'),
    (date(2026, 10, 27), 'Su mamá le ayuda con la tarea. Su mamá está más tranquila. Su amiga la invitó.'),
]


def add_notes(patient, sessions=SESSIONS):
    return [Note.objects.create(patient=patient, session_date=day, content=text) for day, text in sessions]


class TextProcessingTests(TestCase):
    def test_lemmatizes_verb_forms_to_the_same_term(self):
        terms = extract_terms('Dormir. Dormía. Duerme. Durmió.')
        self.assertEqual(terms['dormir'][1], 4)

    def test_normalizes_case_and_accents(self):
        terms = extract_terms('MAMÁ llegó. Su mama volvió. mamá.')
        self.assertEqual(terms['mama'], ('mamá', 3))

    def test_removes_stopwords_and_clinical_noise(self):
        terms = extract_terms('La paciente refiere que en la sesión comenta y menciona que está con ellos.')
        self.assertEqual(terms, {})

    def test_detects_bigrams_with_meaningful_openers(self):
        terms = extract_terms('No quiere ir. Su mamá llegó. Su mamá se fue.')
        self.assertEqual(terms['no querer'], ('no quiere', 1))
        self.assertEqual(terms['su mama'], ('su mamá', 2))

    def test_bigrams_do_not_cross_sentences(self):
        terms = extract_terms('Habla de la escuela. Mamá llegó.')
        self.assertNotIn('escuela mama', terms)

    def test_lemma_fixes_from_the_repo(self):
        self.assertIn('amiga', extract_terms('Su amiga la defendió.'))

    def test_normalize_term_for_themes(self):
        self.assertEqual(normalize_term('Duerme'), 'dormir')
        self.assertEqual(normalize_term('su Mamá'), 'su mama')
        self.assertEqual(normalize_term('123'), '')


class NoteTermStorageTests(TestCase):
    def setUp(self):
        self.patient = make_record(make_psychologist())['patient']

    def test_counts_are_saved_when_a_note_is_created_and_edited(self):
        note = Note.objects.create(patient=self.patient, content='Duerme mal. Dormía poco.')
        self.assertEqual(NoteTerm.objects.get(note=note, term='dormir').count, 2)
        note.content = 'Habla de la escuela.'
        note.save()
        self.assertFalse(NoteTerm.objects.filter(note=note, term='dormir').exists())
        self.assertTrue(NoteTerm.objects.filter(note=note, term='escuela').exists())

    def test_reprocess_command_rebuilds_counts(self):
        note = Note.objects.create(patient=self.patient, content='Duerme mal.')
        NoteTerm.objects.filter(note=note).delete()
        out = StringIO()
        call_command('reprocess_note_terms', stdout=out)
        self.assertIn('1 nota procesada', out.getvalue())
        self.assertNotIn('Duerme', out.getvalue())   # nunca imprime contenido
        self.assertTrue(NoteTerm.objects.filter(note=note, term='dormir').exists())

    def test_stale_counts_are_repaired_when_the_report_is_built(self):
        notes = add_notes(self.patient)
        NoteTerm.objects.filter(note__in=notes).delete()
        report = build_report(self.patient, self.patient.psychologist, OPTIONS)
        self.assertIn('escuela', [item.key for item in report['items']])


class TrendTests(TestCase):
    @override_settings(ANALYSIS_TREND_THRESHOLD=0.3)
    def test_trend_compares_recent_half_with_older_half(self):
        self.assertEqual(trend_of([0, 1, 2, 3]), 'up')
        self.assertEqual(trend_of([3, 2, 1, 0]), 'down')
        self.assertEqual(trend_of([2, 2, 2, 2]), 'stable')
        self.assertEqual(trend_of([0, 0, 0, 1]), 'up')
        self.assertEqual(trend_of([0, 0, 0, 0]), 'stable')

    def test_threshold_is_configurable(self):
        with override_settings(ANALYSIS_TREND_THRESHOLD=0.3):
            self.assertEqual(trend_of([4, 4, 5, 5]), 'stable')   # +25 %
        with override_settings(ANALYSIS_TREND_THRESHOLD=0.1):
            self.assertEqual(trend_of([4, 4, 5, 5]), 'up')

    def test_odd_number_of_sessions_puts_the_middle_one_in_the_recent_half(self):
        self.assertEqual(trend_of([0, 1, 1], threshold=0.3), 'up')


class ReportTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.patient = make_record(self.user)['patient']   # trae una nota activa y una archivada
        Note.objects.filter(patient=self.patient).update(session_date=date(2026, 1, 1))
        add_notes(self.patient)

    def report(self, **options):
        return build_report(self.patient, self.user, {**OPTIONS, **options})

    def test_items_have_counts_per_session_in_date_order(self):
        report = self.report(rango='5')
        mama = next(item for item in report['items'] if item.key == 'mama')
        self.assertEqual(mama.counts[-4:], [0, 1, 1, 2])
        self.assertEqual([s['date'] for s in report['sessions']], sorted(s['date'] for s in report['sessions']))
        self.assertEqual(mama.trend, 'up')

    def test_ignored_terms_are_left_out(self):
        IgnoredTerm.objects.create(psychologist=self.user, term='escuela', label='escuela')
        keys = [item.key for item in self.report()['items']]
        self.assertNotIn('escuela', keys)
        self.assertIn('mama', keys)

    def test_themes_group_synonyms_without_double_counting(self):
        Theme.objects.create(psychologist=self.user, name='Sueño', terms='dormir\npesadilla\ninsomnio')
        Theme.objects.create(psychologist=self.user, name='Familia', terms='mamá, su mamá')
        report = self.report(vista='temas')
        by_label = {item.label: item for item in report['items']}
        self.assertEqual(by_label['Sueño'].total, 4)      # dormía, pesadillas, duerme, durmió
        self.assertEqual(by_label['Familia'].total, 4)    # «su mamá» no se cuenta dos veces

    def test_themes_of_another_psychologist_are_not_used(self):
        Theme.objects.create(psychologist=make_psychologist('Otro'), name='Ajeno', terms='escuela')
        self.assertTrue(self.report(vista='temas')['themes_missing'])

    def test_archived_notes_are_excluded_unless_requested(self):
        self.assertEqual(self.report()['note_count'], 5)
        self.assertEqual(self.report(archivadas=True)['note_count'], 6)

    def test_ranges(self):
        self.assertEqual(self.report(rango='5')['note_count'], 5)
        Note.objects.create(patient=self.patient, content='', image='nota.png')  # solo imagen: no cuenta
        self.assertEqual(self.report()['note_count'], 5)
        report = self.report(rango='fechas', desde=date(2026, 10, 10), hasta=date(2026, 10, 25))
        self.assertEqual(report['note_count'], 2)

    def test_snippets_link_to_the_note_and_mark_the_word(self):
        escuela = next(item for item in self.report()['items'] if item.key == 'escuela')
        self.assertLessEqual(len(escuela.snippets), 5)
        snippet = escuela.snippets[0]
        self.assertEqual(snippet['match'].lower(), 'escuela')
        self.assertTrue(snippet['url'].startswith('/patients/notes/'))
        self.assertEqual(snippet['date'], date(2026, 10, 20))   # la más reciente primero

    def test_fewer_than_three_notes_is_not_enough(self):
        report = self.report(rango='fechas', desde=date(2026, 10, 20), hasta=None)
        self.assertFalse(report['enough'])
        self.assertEqual(report['items'], [])


class AnalysisTabTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = make_psychologist('Ana')
        cls.beto = make_psychologist('Beto')
        cls.mine = make_record(cls.ana)['patient']
        cls.other = make_record(cls.beto, first_name='Ajena')['patient']
        add_notes(cls.mine)
        add_notes(cls.other)

    def setUp(self):
        self.client.login(username=self.ana.email, password=PASSWORD)

    def url(self, patient, **query):
        return reverse('patient_detail', kwargs={'pk': patient.pk}) + '?' + '&'.join(
            f'{key}={value}' for key, value in {'seccion': 'analisis', **query}.items())

    def test_tab_renders_bubbles_heatmap_and_disclaimer(self):
        response = self.client.get(self.url(self.mine))
        self.assertContains(response, 'la interpretación clínica es tuya')
        self.assertContains(response, 'id="analysis-data"')
        self.assertContains(response, 'class="heatmap"')
        self.assertContains(response, 'js/patients/analysis.js')
        html = response.content.decode()
        data = json.loads(html.split('id="analysis-data" type="application/json">')[1].split('</script>')[0])
        self.assertTrue(any(bubble['label'] == 'escuela' for bubble in data))

    def test_opening_the_tab_is_logged_as_analysis_view(self):
        self.client.get(self.url(self.mine))
        entry = AccessLog.objects.get(patient=self.mine)
        self.assertEqual(entry.action, AccessLog.ANALYSIS_VIEW)
        self.assertEqual(entry.detail, '')

    def test_other_psychologists_patient_returns_404(self):
        self.assertEqual(self.client.get(self.url(self.other)).status_code, 404)
        response = self.client.post(reverse('analysis_ignore_term', kwargs={'pk': self.other.pk}),
                                    {'term': 'escuela', 'label': 'escuela'})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(IgnoredTerm.objects.exists())

    def test_empty_state_with_fewer_than_three_notes(self):
        patient = make_record(self.ana, first_name='Nueva')['patient']   # una nota activa
        response = self.client.get(self.url(patient))
        self.assertContains(response, 'Aún no hay suficientes notas')
        self.assertNotContains(response, 'id="analysis-data"')

    def test_no_clinical_terms_in_title_or_redirect_urls(self):
        response = self.client.get(self.url(self.mine))
        title = response.content.decode().split('<title>')[1].split('</title>')[0]
        self.assertNotIn('escuela', title)
        response = self.client.post(reverse('analysis_ignore_term', kwargs={'pk': self.mine.pk}),
                                    {'term': 'escuela', 'label': 'escuela', 'rango': '5'})
        self.assertNotIn('escuela', response['Location'])
        self.assertIn('rango=5', response['Location'])
        self.assertTrue(IgnoredTerm.objects.filter(psychologist=self.ana, term='escuela').exists())

    def test_ignore_rejects_malformed_terms(self):
        response = self.client.post(reverse('analysis_ignore_term', kwargs={'pk': self.mine.pk}),
                                    {'term': '<script>', 'label': 'x'})
        self.assertEqual(response.status_code, 404)

    def test_bad_date_range_shows_error_and_does_not_crash(self):
        response = self.client.get(self.url(self.mine, desde='2026-12-01', hasta='2026-01-01'))
        self.assertContains(response, 'debe ser igual o posterior')


class AnalysisSettingsTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.beto = make_psychologist('Beto')
        self.client.login(username=self.ana.email, password=PASSWORD)

    def test_create_theme_and_list_only_own(self):
        Theme.objects.create(psychologist=self.beto, name='Ajeno', terms='x')
        response = self.client.post(reverse('theme_create'),
                                    {'name': 'Sueño', 'terms': 'dormir, insomnio', 'color': 'teal'})
        self.assertRedirects(response, reverse('analysis_settings'))
        theme = Theme.objects.get(psychologist=self.ana)
        self.assertEqual(theme.keys(), {'dormir', 'insomnio'})
        page = self.client.get(reverse('analysis_settings'))
        self.assertContains(page, 'Sueño')
        self.assertNotContains(page, 'Ajeno')

    def test_theme_validation(self):
        response = self.client.post(reverse('theme_create'), {'name': 'X', 'terms': 'una frase de cuatro palabras',
                                                              'color': 'navy'})
        self.assertContains(response, 'una o dos palabras')
        Theme.objects.create(psychologist=self.ana, name='Sueño', terms='dormir')
        response = self.client.post(reverse('theme_create'), {'name': 'sueño', 'terms': 'x', 'color': 'navy'})
        self.assertContains(response, 'Ya tienes un tema con ese nombre')

    def test_cannot_touch_other_psychologists_themes_or_ignored_terms(self):
        theme = Theme.objects.create(psychologist=self.beto, name='Ajeno', terms='x')
        ignored = IgnoredTerm.objects.create(psychologist=self.beto, term='x', label='x')
        self.assertEqual(self.client.get(reverse('theme_edit', kwargs={'pk': theme.pk})).status_code, 404)
        self.assertEqual(self.client.post(reverse('theme_delete', kwargs={'pk': theme.pk})).status_code, 404)
        self.assertEqual(self.client.post(reverse('ignored_term_restore', kwargs={'pk': ignored.pk})).status_code, 404)
        self.assertTrue(Theme.objects.filter(pk=theme.pk).exists())
        self.assertTrue(IgnoredTerm.objects.filter(pk=ignored.pk).exists())

    def test_delete_theme_and_restore_ignored_term(self):
        theme = Theme.objects.create(psychologist=self.ana, name='Sueño', terms='dormir')
        ignored = IgnoredTerm.objects.create(psychologist=self.ana, term='x', label='x')
        self.client.post(reverse('theme_delete', kwargs={'pk': theme.pk}))
        self.client.post(reverse('ignored_term_restore', kwargs={'pk': ignored.pk}))
        self.assertFalse(Theme.objects.exists())
        self.assertFalse(IgnoredTerm.objects.exists())
