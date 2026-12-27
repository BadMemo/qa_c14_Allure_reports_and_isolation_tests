import os
import pytest
import requests
from dotenv import load_dotenv
from api_client import CourierAPIClient
from models import CourierModel
import allure
import json

load_dotenv()


@pytest.fixture(scope="session")
def client():
    base_url = os.getenv("API_BASE_URL", "http://127.0.0.1:5001/api")
    token = os.getenv("AUTH_TOKEN", "test_token_123")
    return CourierAPIClient(base_url, token)


@pytest.fixture
def new_courier_data():
    return {
        "first_name": "Мария",
        "last_name": "Сидорова",
        "phone": "+79997654321"
    }


@pytest.mark.usefixtures("fake_server")
class TestCourierClient:

    # --- Позитивные тесты ---

    def test_get_courier_by_id(self, client, created_courier):
        """Получение курьера — проверка через pydantic-модель."""
        
        courier_id, _ = created_courier

        with allure.step("Получение курьера по ID"):
            courier = client.get_courier_by_id(courier_id)
            allure.attach(
                name="Ответ API",
                body=json.dumps(courier, ensure_ascii=False),
                attachment_type=allure.attachment_type.JSON
            )

        with allure.step("Валидация модели и проверка полей"):
            courier = client.get_courier_by_id(courier_id)
            validated = CourierModel(**courier)
            assert validated.id == courier_id
            assert validated.first_name == "Иван"

    def test_create_courier(self, client, created_courier):
        courier_id, courier_data = created_courier  

        with allure.step("Проверка ответа создания"):
            assert courier_id > 0 

        with allure.step("Валидация модели и проверка полей"):
            courier_from_api = client.get_courier_by_id(courier_id)
            validated = CourierModel(**courier_from_api)
            assert validated.first_name == "Иван"
            assert validated.id == courier_id 

    def test_update_courier(self, client, created_courier):
        """Обновление имени курьера."""
        courier_id, _ = created_courier
        update_first_name = {"first_name": "Пётр"}
        with allure.step("Обновление имени курьера"):
            allure.attach(
                name="Измененные данные курьера",
                body=json.dumps(update_first_name, ensure_ascii=False),
                attachment_type=allure.attachment_type.JSON
            )
        updated = client.update_courier(courier_id, update_first_name)
        with allure.step("Проверка обновления имени курьера"):
            validated = CourierModel(**updated)
            assert validated.first_name == "Пётр"
            assert validated.id == courier_id

    def test_delete_courier(self, client, created_courier):

        courier_id, _ = created_courier

        with allure.step("Удаление курьера"):
            client.delete_courier(courier_id)

        with allure.step("Проверка, что курьер удалён"):
            with pytest.raises(requests.exceptions.HTTPError) as exc_info:

                client.get_courier_by_id(courier_id)

            allure.attach(
                name="Текст ошибки",
                body=str(exc_info.value),
                attachment_type=allure.attachment_type.TEXT
            )
    # --- Негативные тесты ---
    def test_create_courier_without_required_field(self, client):
        """Создание без first_name — ошибка 400."""
        invalid_data = {"last_name": "Безымянный"}

        with allure.step("Попытка создать курьера без first_name — ошибка 400"):
            allure.attach(
                name="Некорректные данные запроса",
                body=json.dumps(invalid_data, ensure_ascii=False),
                attachment_type=allure.attachment_type.JSON
            )

        with pytest.raises(requests.exceptions.HTTPError) as exc_info:
            client.create_courier(invalid_data)


        assert exc_info.value.response.status_code == 400

        allure.attach(
            name="Текст ошибки API",
            body=str(exc_info.value),
            attachment_type=allure.attachment_type.TEXT
        ) 


    def test_update_nonexistent_courier(self, client):
        """Обновление несуществующего курьера — ошибка 404."""
        invalid_data = {"first_name": "Призрак"}

        with allure.step("Попытка изменить несуществующего курьера — ошибка 404"):
            allure.attach(
                name="Некорректные данные запроса",
                body=json.dumps(invalid_data, ensure_ascii=False),
                attachment_type=allure.attachment_type.JSON
            )

        with pytest.raises(requests.exceptions.HTTPError) as exc_info:
            client.update_courier(99999, invalid_data)

        # Проверяем, что код ошибки именно 404
        assert exc_info.value.response.status_code == 404

        allure.attach(
            name="Текст ошибки API",
            body=str(exc_info.value),
            attachment_type=allure.attachment_type.TEXT
        ) 
    def test_connection_error_on_unreachable_server(self, monkeypatch):
        """Клиент пробрасывает ConnectionError наружу при сетевом сбое."""

        with allure.step("Подменяем requests.get на функцию с сетевым сбоем"):
            # Среда проверки может перехватывать сеть, поэтому сетевой сбой
            # моделируем детерминированно: подменяем requests.get
            def raise_connection_error(*args, **kwargs):
                raise requests.exceptions.ConnectionError(
                    "Соединение не установлено: сервер недоступен"
                )

            monkeypatch.setattr(requests, "get", raise_connection_error)

        with allure.step("Создаём клиента для недоступного сервера"):
            bad_client = CourierAPIClient("http://127.0.0.1:59999/api", "test_token_123")

        with allure.step("Ожидаем ConnectionError при запросе"):
            with pytest.raises(requests.exceptions.ConnectionError) as exc_info:
                bad_client.get_courier_by_id(1)

        allure.attach(
            str(exc_info.value),
            name="Текст исключения ConnectionError",
            attachment_type=allure.attachment_type.TEXT,
        )
