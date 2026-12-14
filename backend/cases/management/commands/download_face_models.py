"""python manage.py download_face_models  -> fetch the face AI model files of FACE_MODEL into backend/face_models/
(buffalo_l: ~280 MB pack, 2 files kept; sface: ~40 MB)"""
from django.core.management.base import BaseCommand, CommandError

from cases import faces


class Command(BaseCommand):
    help = "Download the face models of FACE_MODEL (buffalo_l or sface) used for photo matching."

    def handle(self, **_):
        try:
            faces.download_models(self.stdout.write)
        except RuntimeError as e:
            raise CommandError(f"{e}. Check the internet connection and try again.")
        faces._models = None  # reload on next use
        if faces.ready():
            self.stdout.write(self.style.SUCCESS("Face models are ready."))
        else:
            raise CommandError("The files downloaded but could not be loaded. Are opencv-python-headless and onnxruntime installed?")
