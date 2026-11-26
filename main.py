import os
import json
import logging
import requests
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# Константы API
YANDEX_DISK_API_BASE = "https://cloud-api.yandex.net/v1/disk/resources"
IPIFY_API_URL = "https://api.ipify.org?format=json"


class IPDetector:
    """Класс для получения текущего IP-адреса пользователя через ipify."""

    def get_ip(self) -> str:
        logging.info("Запрос текущего IP-адреса через ipify...")
        try:
            response = requests.get(IPIFY_API_URL, timeout=10)
            response.raise_for_status()
            ip_address = response.json().get("ip")
            logging.info(f"Текущий IP-адрес: {ip_address}")
            return ip_address
        except requests.exceptions.RequestException as e:
            logging.error(f"Ошибка при получении IP-адреса: {e}")
            raise


class GeoLocator:
    """Класс для получения географической информации по IP через ipinfo.io."""

    def get_geo_data(self, ip_address: str) -> dict:
        logging.info(f"Запрос геоданных для IP: {ip_address}...")
        url = f"https://ipinfo.io/{ip_address}/geo"
        headers = {"User-Agent": "Mozilla/5.0"}

        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            geo_data = response.json()
            logging.info("Геоданные успешно получены.")
            return geo_data
        except requests.exceptions.RequestException as e:
            logging.error(f"Ошибка при получении геоданных: {e}")
            raise


class YandexDiskUploader:
    """Класс для работы с REST API Яндекс.Диска."""

    def __init__(self):
        self.token = os.getenv("YANDEX_DISK_TOKEN")
        if not self.token:
            raise ValueError("Токен Яндекс.Диска не найден в файле .env")
        self.headers = {"Authorization": f"OAuth {self.token}"}

    def create_folder(self, folder_path: str) -> None:
        logging.info(f"Проверка/создание папки: {folder_path}")
        params = {"path": folder_path}
        response = requests.put(YANDEX_DISK_API_BASE, headers=self.headers, params=params)

        if response.status_code in [201, 409]:
            logging.info("Папка готова к работе.")
        else:
            response.raise_for_status()

    def get_upload_link(self, file_path: str) -> str:
        params = {"path": file_path, "overwrite": "true"}
        response = requests.get(
            f"{YANDEX_DISK_API_BASE}/upload",
            headers=self.headers,
            params=params
        )
        response.raise_for_status()
        return response.json()["href"]

    def upload_json_over_the_air(self, folder_path: str, filename: str, data: dict) -> None:
        """
        Загружает JSON-файл на Яндекс.Диск напрямую из оперативной памяти.
        Гарантирует отсутствие лишних файлов на локальном компьютере.
        """
        file_path = f"{folder_path}/{filename}"
        upload_link = self.get_upload_link(file_path)

        # Преобразуем словарь в JSON-строку, а затем в байты (in-memory)
        json_bytes = json.dumps(data, indent=4, ensure_ascii=False).encode('utf-8')

        logging.info(f"Загрузка файла '{filename}' на Яндекс.Диск (по воздуху)...")
        upload_response = requests.put(
            upload_link,
            data=json_bytes,
            headers={"Content-Length": str(len(json_bytes))},
            timeout=30
        )

        if upload_response.status_code not in [200, 201]:
            logging.error(f"Ошибка загрузки на Яндекс.Диск: {upload_response.status_code}")
            logging.error(f"Детали: {upload_response.text}")
            upload_response.raise_for_status()

        logging.info("Файл успешно загружен на Яндекс.Диск!")


def main():
    logging.info("=== Запуск программы IP Detector ===")

    # Определяем путь папки на Яндекс.Диске
    folder_name = "ip_detector_results"
    yandex_folder_path = f"disk:/{folder_name}"
    json_filename = "ip_geo_data.json"

    try:
        # 1. Инициализация классов (сервисов)
        ip_detector = IPDetector()
        geo_locator = GeoLocator()
        yandex_uploader = YandexDiskUploader()

        # 2. Получение IP-адреса
        current_ip = ip_detector.get_ip()

        # 3. Получение геоданных
        geo_data = geo_locator.get_geo_data(current_ip)

        # 4. Создание папки на Яндекс.Диске
        yandex_uploader.create_folder(yandex_folder_path)

        # 5. Загрузка данных "по воздуху" без сохранения на локальный диск
        yandex_uploader.upload_json_over_the_air(
            folder_path=yandex_folder_path,
            filename=json_filename,
            data=geo_data
        )

        logging.info("=" * 50)
        logging.info("ПРОГРАММА УСПЕШНО ЗАВЕРШЕНА!")
        logging.info(f"Проверьте папку '{folder_name}' на вашем Яндекс.Диске.")
        logging.info("Локальные файлы не создавались (требование выполнено).")
        logging.info("=" * 50)

    except Exception as e:
        logging.critical(f"Критическая ошибка выполнения программы: {e}")


if __name__ == "__main__":
    main()