import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Ufi

ApplicationWindow {
    id: window
    width: 1200; height: 760; visible: true
    title: "UFI prototype (QML)"
    color: theme.bg

    RowLayout {
        anchors.fill: parent; anchors.margins: 10; spacing: 10

        Rectangle {
            Layout.preferredWidth: 190; Layout.fillHeight: true; radius: 12; color: theme.panel
            ListView {
                anchors.fill: parent; anchors.margins: 8; spacing: 4
                model: sections
                currentIndex: 1
                delegate: ItemDelegate {
                    required property string modelData
                    required property int index
                    width: ListView.view.width
                    onClicked: ListView.view.currentIndex = index
                    contentItem: Text { text: modelData; color: theme.text; font.pixelSize: 13 }
                    background: Rectangle {
                        radius: 8
                        color: parent.ListView.isCurrentItem ? theme.accent
                             : parent.hovered ? "#222b3a" : "transparent"
                        Behavior on color { ColorAnimation { duration: 120 } }
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10

            RowLayout {
                Layout.fillHeight: true; spacing: 10
                Rectangle {
                    Layout.preferredWidth: 330; Layout.fillHeight: true; radius: 12; color: theme.panel
                    ListView {
                        anchors.fill: parent; anchors.margins: 10
                        model: folders
                        delegate: Item {
                            required property var modelData
                            width: ListView.view.width; height: 28
                            Text {
                                x: modelData.depth * 16; anchors.verticalCenter: parent.verticalCenter
                                text: modelData.name; color: theme.text; font.pixelSize: 13
                            }
                            Rectangle {
                                x: parent.width - 100; width: modelData.share; height: 14; radius: 4
                                anchors.verticalCenter: parent.verticalCenter
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0; color: "#1f4f99" }
                                    GradientStop { position: 1; color: theme.accent }
                                }
                            }
                            Text {
                                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                text: modelData.share + "%"; color: theme.text; font.pixelSize: 12
                            }
                        }
                    }
                }
                Treemap { objectName: "treemap"; Layout.fillWidth: true; Layout.fillHeight: true }
            }

            RowLayout {
                spacing: 10
                Text { text: "Scanning home"; color: theme.text }
                ProgressBar {
                    Layout.fillWidth: true; value: 0.64
                    background: Rectangle { implicitHeight: 8; radius: 4; color: theme.panel }
                    contentItem: Item {
                        Rectangle { width: parent.width * 0.64; height: 8; radius: 4; color: theme.accent }
                    }
                }
                Text { text: "64%   " + fileCount + " files"; color: theme.text }
                Button {
                    text: "Cancel"
                    contentItem: Text { text: parent.text; color: theme.text; horizontalAlignment: Text.AlignHCenter }
                    background: Rectangle { implicitWidth: 90; implicitHeight: 30; radius: 8; color: theme.panel; border.color: "#2a3445" }
                }
            }
        }
    }
}
