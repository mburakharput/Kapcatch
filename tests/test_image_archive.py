import io
import sys
import tempfile
import unittest
import zipfile
from email.message import Message
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native-messaging'))
from image_archive import archive_images, allowed_image, ImageRedirect

class ArchiveTests(unittest.TestCase):
    def test_selection_zip_names_collisions_and_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            header=Message()
            header['Content-Type']='image/png'
            def response(*args, **kwargs):
                data=io.BytesIO(b'PNG test image')
                data.headers=header
                return data
            message={'userConfirmed':True, 'outputDir':folder, 'title':'Başlık/deneme',
                     'images':[{'url':'https://pbs.twimg.com/media/a?format=png'},
                               {'url':'https://scontent.cdninstagram.com/image.jpg'}]}
            with patch('image_archive.validate_folder',return_value=folder), patch('image_archive.build_opener') as factory:
                factory.return_value.open.side_effect=response
                first=archive_images(message)
                second=archive_images(message)
            self.assertNotEqual(first['path'],second['path'])
            self.assertNotIn('/',Path(first['path']).name)
            with zipfile.ZipFile(first['path']) as bundle:
                self.assertEqual(bundle.namelist(),['001 - Başlık_deneme.png','002 - Başlık_deneme.png'])
                self.assertEqual(bundle.read(bundle.namelist()[0]),b'PNG test image')

    def test_partial_failure_leaves_no_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch('image_archive.validate_folder',return_value=folder), patch('image_archive.build_opener') as factory:
                factory.return_value.open.side_effect=RuntimeError('source failed')
                with self.assertRaises(RuntimeError):
                    archive_images({'userConfirmed':True,'outputDir':folder,'images':[{'url':'https://pbs.twimg.com/media/a'}]})
            self.assertEqual(list(Path(folder).iterdir()),[])

    def test_consent_and_untrusted_urls(self):
        with self.assertRaises(ValueError):
            archive_images({'images':[{'url':'https://pbs.twimg.com/media/a'}]})
        for url in ('https://pbs.twimg.com.evil.test/a','http://pbs.twimg.com/a',
                    'https://user@pbs.twimg.com/a','https://pbs.twimg.com:80/a','https://127.0.0.1/a'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                allowed_image(url)
        with self.assertRaises(ValueError):
            ImageRedirect().redirect_request(None,None,302,'',{},'https://localhost/a')
