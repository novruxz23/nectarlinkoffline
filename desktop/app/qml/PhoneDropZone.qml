// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Shapes
import QtQuick.Window
import app.nectarlink

// The phone icon: a small black phone at the middle of the screen's right edge,
// shown while a PC window is being dragged. Hold the window over it and a ring
// counts 3, 2, 1; at the end the window goes to the phone (it stays where it is on
// the PC and keeps its size; the phone shows it in an overlay). Moving away
// resets the count. The pointer is read by the app, not by this window, so it never
// takes focus from the window being dragged. Only instantiated while a drag is going.
Window {
    id: zone

    title: qsTr("NectarLink Phone")
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        | Qt.WindowTransparentForInput
    color: "transparent"
    visible: true

    // The work area (the screen minus the taskbar), as the Shelf finds it.
    property var workArea: AppController.workArea()
    readonly property real dpr: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
    readonly property real areaX: workArea && workArea.width ? workArea.x / dpr : Screen.virtualX
    readonly property real areaY: workArea && workArea.height ? workArea.y / dpr : Screen.virtualY
    readonly property real areaW: workArea && workArea.width ? workArea.width / dpr : Screen.desktopAvailableWidth
    readonly property real areaH: workArea && workArea.height ? workArea.height / dpr : Screen.desktopAvailableHeight

    // The same size the app hit-tests against (pc_window.rs): flush with the right edge.
    width: 96
    height: 96
    x: areaX + areaW - width
    y: areaY + Math.round((areaH - height) / 2)

    readonly property bool over: AppController.windowDragOver
    // 0 to 1 over the three seconds the window is held over the icon.
    property real progress: 0
    readonly property int secondsLeft: Math.max(1, Math.ceil(3 - progress * 3))

    onOverChanged: if (!over) progress = 0

    NumberAnimation {
        id: countdown
        target: zone
        property: "progress"
        from: 0
        to: 1
        duration: 3000
        running: zone.over
    }

    Item {
        id: stage
        anchors.fill: parent
        opacity: 0
        scale: 0.85
        Component.onCompleted: { opacity = 1; scale = 1 }
        Behavior on opacity { enabled: !Theme.reduceMotion; NumberAnimation { duration: 160 } }
        Behavior on scale { enabled: !Theme.reduceMotion; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

        Accessible.role: Accessible.Indicator
        Accessible.name: qsTr("Hold the window here to show it on the phone")

        // The ring: a faint track, and the part that has run.
        Shape {
            anchors.fill: parent
            visible: zone.over
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: Qt.rgba(1, 1, 1, 0.28)
                strokeWidth: 5
                fillColor: "transparent"
                PathAngleArc {
                    centerX: 48; centerY: 48
                    radiusX: 42; radiusY: 42
                    startAngle: 0; sweepAngle: 360
                }
            }
            ShapePath {
                strokeColor: Theme.primary
                strokeWidth: 5
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                PathAngleArc {
                    centerX: 48; centerY: 48
                    radiusX: 42; radiusY: 42
                    startAngle: -90; sweepAngle: 360 * zone.progress
                }
            }
        }

        // The phone: black, with a thin light edge so it shows on a dark wallpaper too.
        Rectangle {
            anchors.centerIn: parent
            width: 44
            height: 66
            radius: 11
            color: "#000000"
            border.width: 1.5
            border.color: zone.over ? Theme.primary : Qt.rgba(1, 1, 1, 0.45)
            scale: zone.over ? 1.05 : 1
            Behavior on scale { enabled: !Theme.reduceMotion; NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

            // At rest: a small phone glyph.
            Icon {
                anchors.centerIn: parent
                width: 24; height: 24
                visible: !zone.over
                stroke: 1.8
                path: Icons.phone
                color: Qt.rgba(1, 1, 1, 0.85)
            }

            // Held over: the count.
            Text {
                anchors.centerIn: parent
                visible: zone.over
                text: zone.secondsLeft
                color: "#FFFFFF"
                font.pixelSize: 30
                font.bold: true
            }
        }
    }
}
