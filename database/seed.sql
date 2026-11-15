INSERT INTO incidents (title, description, category, severity, status)
VALUES
    ('Сбой доступа к порталу', 'После смены пароля пользователь не смог войти в портал.', 'access', 'medium', 'new'),
    ('Ошибка конфигурации сервиса', 'После изменения настроек сервис перестал отвечать на запросы.', 'configuration', 'low', 'in_progress');

INSERT INTO app_meta (key, value) VALUES ('seed_v1', 'applied');

