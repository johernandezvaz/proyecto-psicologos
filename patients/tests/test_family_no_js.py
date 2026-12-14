"""U4: agregar y quitar familiares sin JavaScript. El servidor manda una fila vacía por grupo y,
en cada familiar guardado, la casilla «Quitar al guardar»."""
from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse

from patients.models import Parent, Sibling
from patients.tests.factories import make_psychologist, make_record


class FormFields(HTMLParser):
    """Lo que enviaría un navegador sin JavaScript: campos del formulario principal, sin <template>."""

    def __init__(self):
        super().__init__()
        self.data, self.in_template, self.in_form, self.textarea, self.select = {}, 0, False, None, None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'template':
            self.in_template += 1
        if tag == 'form' and attrs.get('enctype') == 'multipart/form-data' or tag == 'form' and 'data-patient-form' in attrs:
            self.in_form = True
        if self.in_template or not self.in_form or 'name' not in attrs and tag != 'option':
            return
        if tag == 'input' and attrs.get('type') not in ('file', 'submit'):
            if attrs.get('type') == 'checkbox':
                if 'checked' in attrs:
                    self.data[attrs['name']] = 'on'
            else:
                self.data[attrs['name']] = attrs.get('value') or ''
        elif tag == 'textarea':
            self.textarea = attrs['name']
            self.data[self.textarea] = ''
        elif tag == 'select':
            self.select = attrs['name']
            self.data.setdefault(self.select, '')
        elif tag == 'option' and self.select and 'selected' in attrs:
            self.data[self.select] = attrs.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'template':
            self.in_template -= 1
        elif tag == 'textarea':
            self.textarea = None
        elif tag == 'select':
            self.select = None
        elif tag == 'form':
            self.in_form = False

    def handle_data(self, data):
        if self.textarea and not self.in_template:
            self.data[self.textarea] += data


class FamilyWithoutJavaScriptTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.client.force_login(self.user)
        self.patient = make_record(self.user)['patient']
        self.url = reverse('patient_edit', args=[self.patient.pk]) + '?seccion=familia'

    def rendered_form(self):
        response = self.client.get(self.url)
        parser = FormFields()
        parser.feed(response.content.decode())
        return response, parser.data

    def test_page_offers_an_empty_row_per_group(self):
        response, data = self.rendered_form()
        for prefix in ('parents', 'siblings', 'household'):
            self.assertEqual(data[f'{prefix}-TOTAL_FORMS'], '2')
            self.assertEqual(data[f'{prefix}-INITIAL_FORMS'], '1')
            self.assertEqual(data[f'{prefix}-1-name'], '')
        self.assertContains(response, 'data-formset-blank', count=3)
        self.assertContains(response, 'Quitar al guardar', count=3)

    def test_saving_untouched_page_changes_nothing(self):
        _, data = self.rendered_form()
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.patient.parents.count(), 1)
        self.assertEqual(self.patient.siblings.count(), 1)
        self.assertEqual(self.patient.household_members.count(), 1)

    def test_filling_the_empty_row_adds_a_member(self):
        _, data = self.rendered_form()
        data['parents-1-name'] = 'Padre nuevo'
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(sorted(Parent.objects.filter(patient=self.patient).values_list('name', flat=True)),
                         ['Madre de ejemplo', 'Padre nuevo'])

    def test_checkbox_removes_a_saved_member(self):
        _, data = self.rendered_form()
        data['siblings-0-DELETE'] = 'on'
        self.client.post(self.url, data)
        self.assertFalse(Sibling.objects.filter(patient=self.patient).exists())
