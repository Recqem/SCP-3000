Apex Drive: импорт машин и осенней дороги в Unreal Engine 5
BMW M5 F90, Audi RS6 Avant C8, Mercedes-AMG E63 S

СПОСОБ 1. Готовый проект (Visual Studio не нужна)
1. Распакуйте архив целиком в короткий путь, например D:\ApexDriveCars.
2. Запустите IMPORT.bat. Если движок не найден, укажите путь: IMPORT.bat "D:\Epic\UE_5.7"
3. Откроется редактор и начнёт импорт. Первый раз это может занять много времени.
   Если после импорта редактор не закрылся сам, закройте его: дальше всё продолжится.
4. Проект откроется на карте /Game/Env/ApexAutumnRoad: осенняя дорога из игры и три машины на ней.
   Вторая карта, /Game/Cars/ApexShowroom, - пустая площадка с теми же машинами.

СПОСОБ 2. Ваш собственный проект UE5
1. Edit > Plugins: включите Python Editor Script Plugin и Editor Scripting Utilities, перезапустите редактор.
2. Сохраните текущую карту: в конце откроется новая.
3. Tools > Execute Python Script: выберите Content\Python\import_all.py из этой папки.
4. Машины появятся в /Game/Cars, окружение в /Game/Env, материалы в /Game/Materials.
   Материалы с теми же именами (M_Apex..., M_Car_...) будут заменены.
5. Нужны Lumen, Nanite и SM6. Если их нет, перенесите настройки из Config\DefaultEngine.ini.

СПОСОБ 3. Сама игра Apex Drive
Скопируйте SourceArt\cars, SourceArt\textures и SourceArt\env в apexdrive_ue5\SourceArt и запустите Scripts\Build.ps1.

РУЧНОЙ ИМПОРТ FBX
SourceArt\cars\<машина>\*.fbx. Размеры в сантиметрах, масштаб 1. Combine Meshes включить, Import Normals, материалы не импортировать.
Каждая деталь стоит на своей оси, её место в машине записано в placement.json (X, Y, Z в сантиметрах).

ЧТО ПОЛУЧИТСЯ
/Game/Cars/<id>/BP_<id>       собранная машина: перетащите на карту. Двери, капот и руль - отдельные компоненты, их можно вращать.
/Game/Cars/<id>/SM_<id>_*     детали
/Game/Cars/<id>/MI_<id>_Paint цвет краски (параметр Color)
/Game/Env/SM_*                деревья, кусты, трава, камни, дома, стены, дорога
/Game/Env/BP_AutumnRoad       расстановка окружения
Сканы камней, кустов и покрытий: Poly Haven, CC0.
Это модели без управления: ездить можно только в игре Apex Drive.

ЕСЛИ НЕ ПОЛУЧИЛОСЬ
Пришлите Import_Report.txt и Saved\Logs\ApexDriveCars.log. Импорт написан без доступа к Unreal Engine и в нём ещё не запускался.
