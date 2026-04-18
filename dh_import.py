from dao.label_studio_dao import LabelStudioDAO
from dao.nextcloud_dao import NextcloudDAO
from parsers.xmp_parser import XMPParser
from generators.task_generator import TaskGenerator
from services.label_studio_service import LabelStudioService

if __name__ == "__main__":
    LABEL_STUDIO_URL = "http://141.26.157.209:8081"
    API_TOKEN="d7236c71261a7d507a57abf4a5174d8cf890c6f3"
    PROJECT_ID = 9
    NC_FOLDER_URL = "https://cloud.uni-koblenz.de/remote.php/webdav/merged2/"
    NC_AUTH = ("nikunjdhola02@uni-koblenz.de", "zXjQN-ecFqR-oJnoX-iaFis-ef9XY")

    ls_dao = LabelStudioDAO(LABEL_STUDIO_URL, API_TOKEN, PROJECT_ID)
    nc_dao = NextcloudDAO(NC_FOLDER_URL, NC_AUTH)
    parser = XMPParser()
    generator = TaskGenerator()
    service = LabelStudioService(ls_dao, nc_dao, parser, generator)

    service.import_xmp_folder(NC_FOLDER_URL)
