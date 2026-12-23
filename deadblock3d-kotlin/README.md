# Dead Block 3D (Мёртвый Квартал) — Android Kotlin Port

Полный порт оригинального Python-проекта (`Kivy + OpenGL ES 2.0`) из репозитория `Bonblon/-` на **Kotlin + Android OpenGL ES 2.0** с сохранением всей игровой логики, мира, экономики и звуков, адаптивным **мультитач-управлением для телефона** и **пиксельным стилем** (`GL_NEAREST` + низкоразрешённый FBO + квантование цвета).

## Автосборка APK на GitHub Actions

При каждом пуше в ветку `kotlin-port` (или `main`) workflow `.github/workflows/build-apk.yml` автоматически:
1. Копирует все 14 оригинальных `.wav` из `assets/sounds/` в `deadblock3d-kotlin/app/src/main/assets/sounds/`.
2. Собирает debug APK через Gradle 8.9 и JDK 17 (`compileSdk 35`, `minSdk 24`).
3. Выкладывает готовый файл во вкладку **Actions → Artifacts → `DeadBlock3D-kotlin-debug-apk`**.

## Локальная сборка APK

1. Скопируйте `assets/sounds/*.wav` в `deadblock3d-kotlin/app/src/main/assets/sounds/`.
2. Откройте папку `deadblock3d-kotlin` в **Android Studio** (JDK 17+, Android SDK 35, `minSdk = 24`).
3. Выберите **Build → Build Bundle(s) / APK(s) → Build APK(s)**.

Разрешения в манифесте: только `VIBRATE` (сетевых разрешений нет).
