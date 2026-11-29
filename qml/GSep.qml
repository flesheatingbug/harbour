import QtQuick
import QtQuick.Controls

MenuSeparator {
    implicitHeight: visible ? 9 : 0
    height: visible ? implicitHeight : 0
    contentItem: Rectangle { implicitHeight: 1; color: fm.theme.line }
}
