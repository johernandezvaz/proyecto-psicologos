from patients.models import WordCloud, Note
from patients.services.text_analysis_service import TextAnalysisService

class WordCloudService:
    def __init__(self):
        self.text_analysis = TextAnalysisService()

    def update_word_clouds(self, patient, text):
        """
        Actualiza la nube de palabras del paciente. Solo existe la nube por paciente:
        la nube "global" mezclaba texto clínico de pacientes de distintos psicólogos y se eliminó.
        """
        # Procesar el texto
        frequencies = self.text_analysis.process_text(text)
        
        # Verificar si hay palabras significativas
        if not frequencies:
            print("No se encontraron palabras significativas para la nube de palabras")
            return
        
        self._update_cloud(patient, frequencies, 'individual')

    def _update_cloud(self, patient, frequencies, cloud_type):
        """
        Actualiza o crea una nube de palabras específica
        """
        try:
            # Si no hay frecuencias y es una nube individual, eliminar la nube existente
            if not frequencies and cloud_type == 'individual':
                WordCloud.objects.filter(patient=patient, cloud_type=cloud_type).delete()
                return

            # Generar imagen de nube de palabras
            image_content = self.text_analysis.generate_wordcloud(frequencies)
            
            # Actualizar o crear nube de palabras
            cloud, created = WordCloud.objects.get_or_create(
                patient=patient,
                cloud_type=cloud_type,
                defaults={'data': frequencies}
            )
            
            if not created:
                # Combinar frecuencias existentes con nuevas
                existing_data = cloud.data
                for word, freq in frequencies.items():
                    existing_data[word] = existing_data.get(word, 0) + freq
                cloud.data = existing_data
            
            # Guardar nueva imagen
            cloud.image.save(
                f'wordcloud_{cloud_type}_{patient.id}.png',
                image_content,
                save=True
            )
        except Exception as e:
            print(f"Error al actualizar la nube de palabras: {str(e)}")
            # No propagar el error para que no afecte el guardado de la nota
