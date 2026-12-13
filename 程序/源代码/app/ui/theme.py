"""全局配色与 Qt 样式表（浅色 + 深绿侧栏，呼应"小麦/农业"主题）。"""

from __future__ import annotations

from string import Template

from PySide6.QtWidgets import QApplication

COLORS = {
    "INK": "#1F2D28",
    "INK_SOFT": "#43524B",
    "MUTED": "#7D8C85",
    "PRIMARY": "#1E6B4F",
    "PRIMARY_HOVER": "#247A5B",
    "PRIMARY_DARK": "#14432F",
    "ACCENT": "#D9A03C",
    "BG": "#F6F4EE",
    "CARD": "#FFFFFF",
    "LINE": "#E8E4D9",
    "DANGER": "#C0392B",
    "SUCCESS": "#1E6B4F",
}

_QSS = Template(
    """
* {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
}
QWidget {
    color: $INK;
    font-size: 13px;
}
QMainWindow, QDialog {
    background: $BG;
}

QFrame#WindowFrame {
    background: $BG;
    border-radius: 16px;
}
QFrame#Sidebar {
    background: qlineargradient(x1:0, y1:0, x2:0.35, y2:1,
                                stop:0 #123B2D, stop:1 #0B281F);
    border-top-left-radius: 16px;
    border-bottom-left-radius: 16px;
}
QFrame#Card {
    background: $CARD;
    border: 1px solid $LINE;
    border-radius: 14px;
}
QFrame#CardFlat {
    background: $CARD;
    border: 1px solid $LINE;
    border-radius: 11px;
}
QFrame#Divider {
    background: $LINE;
    border: none;
    max-height: 1px;
    min-height: 1px;
}
QFrame#SidebarDivider {
    background: rgba(255, 255, 255, 26);
    border: none;
    max-height: 1px;
    min-height: 1px;
}

QLabel {
    background: transparent;
}
QLabel#H1 {
    font-size: 21px;
    font-weight: 700;
    color: $INK;
}
QLabel#H2 {
    font-size: 15px;
    font-weight: 700;
    color: $INK;
}
QLabel#H3 {
    font-size: 13.5px;
    font-weight: 600;
}
QLabel#Sub {
    font-size: 12px;
    color: $MUTED;
}
QLabel#Caption {
    font-size: 11.5px;
    color: $MUTED;
}
QLabel#KpiLabel {
    font-size: 11.5px;
    color: $MUTED;
}
QLabel#KpiValue {
    font-size: 23px;
    font-weight: 700;
    color: $INK;
}
QLabel#KpiValueSmall {
    font-size: 17px;
    font-weight: 700;
    color: $INK;
}
QLabel#FieldLabel {
    font-size: 12px;
    color: $INK_SOFT;
    font-weight: 600;
}
QFrame#FormulaPanel {
    background: #F7FAF4;
    border: 1px solid #DCE7D6;
    border-radius: 10px;
}
QLabel#FormulaTitle {
    font-size: 11px;
    color: #6E8C7D;
    font-weight: 600;
}
QLabel#Formula {
    font-family: "Cambria Math", "Times New Roman", "Microsoft YaHei UI";
    font-size: 15px;
    color: #14432F;
}
QLabel#FormulaFit {
    font-family: "Cambria Math", "Times New Roman", "Microsoft YaHei UI";
    font-size: 13px;
    color: #1F2D28;
}
QLabel#Error {
    color: $DANGER;
    font-size: 12px;
}
QLabel#Success {
    color: $SUCCESS;
    font-size: 12px;
}
QFrame#BrandPanel {
    background: qlineargradient(x1:0, y1:0, x2:0.6, y2:1,
                                stop:0 #164937, stop:0.55 #113A2C, stop:1 #0A241B);
    border-top-left-radius: 16px;
    border-bottom-left-radius: 16px;
}
QLabel#BrandTitle {
    font-size: 27px;
    font-weight: 700;
    color: #FFFFFF;
}
QLabel#BrandSub {
    font-size: 11.5px;
    color: #A3BDAF;
}
QLabel#BrandEng {
    font-size: 9px;
    color: $ACCENT;
    font-weight: 600;
}
QLabel#BrandSmall {
    font-size: 12.5px;
    color: #E7F0EA;
    font-weight: 600;
}
QLabel#BrandBullet {
    font-size: 11.5px;
    color: #C3D6CA;
}
QLabel#BrandDot {
    background: $ACCENT;
    border-radius: 2px;
}
QLabel#BrandFoot {
    font-size: 10px;
    color: #6F8E80;
}
QLabel#LoginTitle {
    font-size: 23px;
    font-weight: 700;
    color: $INK;
}
QLabel#Chip {
    background: #F1EEE5;
    color: $INK_SOFT;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
}
QLabel#ChipGreen {
    background: #E6F1EA;
    color: $PRIMARY;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
}
QLabel#ChipAmber {
    background: #FBF0DA;
    color: #96661A;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
}
QLabel#ChipGrey {
    background: #EFECE4;
    color: #857F70;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
}
QLabel#Avatar {
    background: $ACCENT;
    color: #123B2D;
    border-radius: 16px;
    font-size: 13px;
    font-weight: 700;
}
QLabel#BrandMark {
    background: $ACCENT;
    color: #123B2D;
    border-radius: 11px;
    font-size: 18px;
    font-weight: 700;
}
QLabel#BrandMarkSmall {
    background: $ACCENT;
    color: #123B2D;
    border-radius: 9px;
    font-size: 15px;
    font-weight: 700;
}
QLabel#SidebarName {
    color: #FFFFFF;
    font-size: 12.5px;
    font-weight: 600;
}
QLabel#SidebarSub {
    color: #8FAA9C;
    font-size: 10.5px;
}
QLabel#SidebarSection {
    color: #6E8C7D;
    font-size: 10px;
    font-weight: 600;
}

QLineEdit {
    background: #F3F1EA;
    border: 1px solid #E4E0D5;
    border-radius: 10px;
    padding: 10px 13px;
    font-size: 13.5px;
    selection-background-color: $PRIMARY;
    selection-color: #FFFFFF;
}
QLineEdit:focus {
    background: #FFFFFF;
    border: 1px solid $PRIMARY;
}
QLineEdit:disabled {
    color: #A7B1AC;
}

QCheckBox {
    font-size: 12px;
    color: $INK_SOFT;
    spacing: 7px;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #CFCABA;
    background: #FFFFFF;
}
QCheckBox::indicator:checked {
    background: $PRIMARY;
    border: 1px solid $PRIMARY;
}

QPushButton#Primary {
    background: $PRIMARY;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 11px 20px;
    font-size: 13.5px;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background: $PRIMARY_HOVER;
}
QPushButton#Primary:pressed {
    background: $PRIMARY_DARK;
}
QPushButton#Primary:disabled {
    background: #BFCFC7;
    color: #F3F6F4;
}
QPushButton#Ghost {
    background: transparent;
    color: $INK_SOFT;
    border: 1px solid #DDD8CB;
    border-radius: 9px;
    padding: 8px 14px;
    font-size: 12.5px;
}
QPushButton#Ghost:hover {
    border-color: $PRIMARY;
    color: $PRIMARY;
}
QPushButton#Ghost:disabled {
    color: #B6B0A2;
    border-color: #EAE6DB;
}
QPushButton#ChipGhost {
    background: transparent;
    color: $INK_SOFT;
    border: 1px solid #DDD8CB;
    border-radius: 9px;
    padding: 0px;
    font-size: 12.5px;
}
QPushButton#ChipGhost:hover {
    border-color: $PRIMARY;
    color: $PRIMARY;
}
QPushButton#ChipGhost:disabled {
    color: #B6B0A2;
    border-color: #EAE6DB;
}
QPushButton#ChipPrimary {
    background: $PRIMARY;
    color: #FFFFFF;
    border: 1px solid $PRIMARY;
    border-radius: 9px;
    padding: 0px;
    font-size: 12.5px;
}
QPushButton#ChipPrimary:hover {
    background: $PRIMARY_HOVER;
}
QPushButton#ChipPrimary:pressed {
    background: $PRIMARY_DARK;
}
QPushButton#Link {
    background: transparent;
    border: none;
    color: $PRIMARY;
    font-size: 12.5px;
    font-weight: 600;
    padding: 2px 4px;
}
QPushButton#Link:hover {
    color: $PRIMARY_HOVER;
}
QPushButton#Nav {
    text-align: left;
    padding: 10px 10px;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 9px;
    color: #AEC6BA;
    font-size: 13px;
    background: transparent;
}
QPushButton#Nav:hover {
    background: rgba(255, 255, 255, 14);
    color: #E9F2EC;
}
QPushButton#Nav:checked {
    background: rgba(255, 255, 255, 20);
    border-left: 3px solid $ACCENT;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#WindowBtn {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: $MUTED;
    font-size: 13px;
}
QPushButton#WindowBtn:hover {
    background: #ECE9DF;
    color: $INK;
}
QPushButton#CloseBtn {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: $MUTED;
    font-size: 13px;
}
QPushButton#CloseBtn:hover {
    background: #F6DCD7;
    color: $DANGER;
}

QComboBox {
    background: #FFFFFF;
    border: 1px solid #E1DCCF;
    border-radius: 9px;
    padding: 7px 12px;
    font-size: 12.5px;
    min-width: 96px;
}
QComboBox:hover {
    border-color: #C9C3B2;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background: #FFFFFF;
    border: 1px solid #E1DCCF;
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: #EAF3ED;
    selection-color: $INK;
}

QTableWidget {
    background: transparent;
    border: none;
    gridline-color: transparent;
    font-size: 12.5px;
    outline: none;
}
QTableWidget::item {
    padding: 7px 6px;
    border-bottom: 1px solid #F1EEE6;
}
QTableWidget::item:selected {
    background: #EAF3ED;
    color: $INK;
}
QHeaderView::section {
    background: #F7F5EF;
    color: $MUTED;
    border: none;
    padding: 8px 6px;
    font-size: 11.5px;
    font-weight: 600;
}

QScrollArea {
    background: transparent;
    border: none;
}
QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #D9D4C6;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #C6C0AE;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 9px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #D9D4C6;
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QToolTip {
    background: #22322B;
    color: #F4F7F5;
    border: none;
    padding: 5px 8px;
    font-size: 11.5px;
}
"""
)


def apply_theme(app: QApplication) -> None:
    app.setStyleSheet(_QSS.substitute(**COLORS))
