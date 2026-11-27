# Armbian Linux на Imaqliq G-Box X (`Q811XS R4`, Amlogic S905X)

Полная инструкция по обходу заблокированного заводского загрузчика и установке **Armbian Linux (mainline 6.12.x)** во внутреннюю память eMMC на ТВ-приставке **Imaqliq G-Box X** (ревизия платы **`IMAQLIQ 10/2020 Q811XS R4`**).

---

## 1. Аппаратные характеристики

- **Плата:** `IMAQLIQ 10/2020 Q811XS R4` (`gbox-x`, variant `1g`)
- **SoC:** Amlogic S905X (GXL Rev D), `FEAT:ADFC318C:0` (Secure Boot отключён)
- **ОЗУ:** 1 ГБ DDR3 (2 чипа из 4 посадочных мест, `Rank0: 1024MB`)
- **eMMC:** Samsung `KLM8G1GETF-B041` 8 ГБ (7.28 GiB, `/dev/mmcblk2`)
- **DTB (Armbian/Mainline):** `meson-gxl-s905x-p212.dtb`
- **UART:** белый 4-pin разъём, скорость `115200 8N1` (питание 3.3V/5V с адаптера не подключать, только `TX`, `RX`, `GND`)

---

## 2. Почему не работают стандартные способы

1. **Залоченный заводской U-Boot (`2015.01`):** выставлен `bootdelay=0`, `bootcmd = run storeboot`, игнорируются `aml_autoscript`, `adb reboot update` и приложения вроде Reboot to LibreELEC.
2. **Кнопка в разъёме AV:** заведена на аналоговый `SARADC` — запускает сброс настроек Android (`wipe_data`), а не режим прошивки/загрузки BootROM.
3. **Задержка питания слота MicroSD:** при холодном старте 3.3V на слоте MicroSD поднимается ~2–3 секунды (`emmc/sd response timeout, cmd8/cmd55`), поэтому холодный старт напрямую с SD-карты часто срывается.
4. **Ориентация eMMC и тестпоинт:**
   - Лазерная метка **Pin 1** на чипе Samsung `4U7` расположена в **левом верхнем углу** (белая точка внизу слева на шелкографии относится к контуру TSOP-48).
   - Резисторы **`4R15` / `4R10` / `4R8`** справа от eMMC — старшие линии данных (`DAT4–DAT7` / `DS`). BootROM при старте читает eMMC в 1-битном режиме (`CLK`, `CMD`, `DAT0`) и их замыкание игнорирует.
   - Рабочая точка для входа в USB Boot — резистор **`4R2`** **снизу** под чипом Samsung `4U7` (в группе `4C4`, `4R4`, `4R2`, `4C5`).

---

## 3. Подготовка

1. Запишите образ **Armbian (`ophub` для S905X, например `Armbian_..._amlogic_s905x_..._bookworm.img.gz`)** на MicroSD-карту.
2. На ПК установите [`pyamlboot`](https://github.com/superna9999/pyamlboot) (нужен `python3` + `pyusb` + `setuptools<75`).
3. Подготовьте кабель **USB-A — USB-A** для подключения приставки к ПК.

---

## 4. Шаг 1: Вход в USB Boot (`1b8e:c003`) и первый запуск Armbian

1. **Выньте MicroSD-карту** из приставки (чтобы BootROM быстрее перешёл к USB).
2. Замкните один из контактов резистора **`4R2`** (снизу под чипом `4U7`) на землю (`GND`, например металлический корпус MicroSD-слота или USB-порта).
3. Не отпуская контакт, подключите кабель **USB-A — USB-A** между ПК и OTG-портом приставки (при необходимости подайте 5V от родного БП).
4. Через 1–2 секунды после появления устройства `1b8e:c003 Amlogic, Inc. GX-CHIP` (в `lsusb`) отпустите замыкание.
5. Загрузите открытый U-Boot (`p212`, `U-Boot 2020.10`) в RAM:
   ```bash
   python3 boot.py p212
   ```
6. На отсчёте `Hit any key to stop autoboot` в UART прервите автозагрузку (`Space` / `Ctrl+C`), чтобы не выполнился штатный `boot.scr` от ophub (он вызывает `Synchronous Abort` в `U-Boot 2020.10`).
7. Аккуратно **вставьте MicroSD-карту** обратно в приставку (не отключая питание) и загрузите Armbian вручную с обязательным отключением релокации `fdt_high` / `initrd_high` для 1 ГБ RAM:
   ```text
   mmc dev 1
   setenv fdt_high 0xffffffffffffffff
   setenv initrd_high 0xffffffffffffffff
   fatload mmc 1:1 0x08080000 zImage
   fatload mmc 1:1 0x13000000 uInitrd
   fatload mmc 1:1 0x01000000 dtb/amlogic/meson-gxl-s905x-p212.dtb
   setenv bootargs "root=UUID=<UUID_раздела_rootfs_на_SD> rootflags=data=writeback rw rootwait rootfstype=ext4 console=ttyAML0,115200n8 no_console_suspend fsck.fix=yes fsck.repair=yes net.ifnames=0"
   booti 0x08080000 0x13000000 0x01000000
   ```
   *(Если убрать `console=tty0` из `bootargs`, весь вывод `initramfs` и `systemd` пойдёт прямо в UART).*

---

## 5. Шаг 2: Установка на внутреннюю eMMC и замена загрузчика

После входа в Armbian (первичная настройка пароля `root`, подключение по Ethernet/SSH):

1. **(Рекомендуется) Снимите бэкап заводского eMMC:**
   ```bash
   mkdir -p /root/emmc_backup
   dd if=/dev/mmcblk2 of=/root/emmc_backup/emmc_first_128M.img bs=1M count=128
   dd if=/dev/mmcblk2 of=/root/emmc_backup/emmc_env_8M.img bs=1M skip=628 count=8
   ```
   Скопируйте бэкапы на ПК.

2. **Установите систему на eMMC:**
   ```bash
   armbian-install -m yes
   ```
   - Выберите ID **`105`** (`HG680P,BTV-9,BTV-10(BX)` -> `s905x`, `meson-gxl-s905x-p212.dtb`).
   - Выберите файловую систему **`1`** (`ext4`).
   - Запишите новый **UUID** раздела `/dev/mmcblk2p2` (`blkid /dev/mmcblk2p2`).

3. **Прошейте открытый загрузчик в аппаратный раздел `mmcblk2boot0` (КРИТИЧНО):**
   Заводской загрузчик приставки хранится в защищённом от записи аппаратном разделе `/dev/mmcblk2boot0`. Пока его не перезаписать, приставка будет продолжать грузить залоченный U-Boot.
   Файл `/boot/u-boot.sd` не подходит (в нём нет заголовка `BL2` / `@AML`). Используйте `/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin` (GXL `p212`, `528:@AML`):
   ```bash
   echo 0 > /sys/block/mmcblk2boot0/force_ro
   echo 0 > /sys/block/mmcblk2boot1/force_ro

   dd if=/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin of=/dev/mmcblk2boot0 bs=1 count=444 conv=fsync
   dd if=/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin of=/dev/mmcblk2boot0 bs=512 skip=1 seek=1 conv=fsync

   dd if=/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin of=/dev/mmcblk2boot1 bs=1 count=444 conv=fsync
   dd if=/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin of=/dev/mmcblk2boot1 bs=512 skip=1 seek=1 conv=fsync

   dd if=/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin of=/dev/mmcblk2 bs=1 count=444 conv=fsync
   dd if=/usr/lib/u-boot/r3300l-u-boot.bin.sd.bin of=/dev/mmcblk2 bs=512 skip=1 seek=1 conv=fsync

   echo 1 > /sys/block/mmcblk2boot0/force_ro
   echo 1 > /sys/block/mmcblk2boot1/force_ro
   sync
   ```

4. **Соберите рабочий `/boot/boot.scr` для `r3300l` U-Boot:**
   В `r3300l-u-boot.bin.sd.bin` внутренняя память eMMC имеет индекс **`mmc 1`**. Сгенерируйте `/boot/boot.scr` скриптом [`scripts/make_boot_scr.py`](scripts/make_boot_scr.py):
   ```bash
   python3 scripts/make_boot_scr.py --mmc 1 --uuid <UUID_раздела_mmcblk2p2> -o /boot/boot.scr
   ```
   *(Если в приставке оставлена MicroSD-карта со старой системой, удалите или переименуйте на ней `boot.scr`, чтобы загрузчик не пытался читать её вместо eMMC).*

5. **Настройка `boot_targets` (при необходимости):**
   При первом старте нового U-Boot в UART можно задать приоритет eMMC, чтобы он не тратил время на PXE:
   ```text
   setenv boot_targets "mmc1 mmc0 usb0"
   saveenv
   ```

---

## 6. Проверка

После выключения и повторного включения питания приставка самостоятельно запускает:
`BootROM -> mmcblk2boot0 (r3300l U-Boot) -> /boot/boot.scr (mmc 1:1) -> Linux 6.12.x (mmcblk2p2)`.
Замыкание `4R2`, USB-кабель и UART больше не требуются.
