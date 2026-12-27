import 'package:flutter/material.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';

/// Vector CustomPainter rendering the RouteVana abstract transit-route "R" mark.
class RouteVanaMark extends StatelessWidget {
  const RouteVanaMark({
    super.key,
    this.size = 48,
    this.darkBackground,
    this.decorative = false,
  });

  final double size;
  final bool? darkBackground;
  final bool decorative;

  @override
  Widget build(BuildContext context) {
    final isDark =
        darkBackground ?? (Theme.of(context).brightness == Brightness.dark);

    final painter = SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _RouteVanaMarkPainter(darkBackground: isDark),
      ),
    );

    if (decorative) {
      return ExcludeSemantics(child: painter);
    }

    return Semantics(
      label: 'RouteVana abstract route R emblem',
      image: true,
      child: painter,
    );
  }
}

class _RouteVanaMarkPainter extends CustomPainter {
  const _RouteVanaMarkPainter({required this.darkBackground});

  final bool darkBackground;

  @override
  void paint(Canvas canvas, Size size) {
    final unit = size.width / 128.0;
    Offset pt(double x, double y) => Offset(x * unit, y * unit);

    final spineAndLoop = Path()
      ..moveTo(34 * unit, 102 * unit)
      ..lineTo(34 * unit, 40 * unit)
      ..cubicTo(34 * unit, 29 * unit, 43 * unit, 22 * unit, 54 * unit, 22 * unit)
      ..lineTo(72 * unit, 22 * unit)
      ..cubicTo(89 * unit, 22 * unit, 98 * unit, 32 * unit, 98 * unit, 46 * unit)
      ..cubicTo(98 * unit, 60 * unit, 88 * unit, 70 * unit, 72 * unit, 70 * unit)
      ..lineTo(34 * unit, 70 * unit);

    final loopPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 14 * unit
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..shader = LinearGradient(
        begin: Alignment.bottomLeft,
        end: Alignment.topRight,
        colors: <Color>[
          darkBackground ? RouteVanaColors.white : RouteVanaColors.mobilityBlue,
          RouteVanaColors.ecoGreen,
        ],
      ).createShader(Offset.zero & size);

    canvas.drawPath(spineAndLoop, loopPaint);

    final legPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 14 * unit
      ..strokeCap = StrokeCap.round
      ..color = RouteVanaColors.ecoGreen;

    canvas.drawLine(pt(56, 70), pt(95, 102), legPaint);

    void drawNode(Offset center, double radius, Color fill, Color stroke, double strokeW) {
      canvas.drawCircle(center, radius, Paint()..color = fill);
      canvas.drawCircle(
        center,
        radius,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = strokeW
          ..color = stroke,
      );
    }

    final borderOnSurface = darkBackground ? RouteVanaColors.deepForest : RouteVanaColors.white;
    drawNode(
      pt(34, 102),
      9 * unit,
      darkBackground ? RouteVanaColors.white : RouteVanaColors.mobilityBlue,
      borderOnSurface,
      3.5 * unit,
    );
    drawNode(
      pt(34, 70),
      8 * unit,
      darkBackground ? RouteVanaColors.deepForest : RouteVanaColors.white,
      darkBackground ? RouteVanaColors.white : RouteVanaColors.deepForest,
      4 * unit,
    );
    drawNode(
      pt(95, 102),
      9 * unit,
      RouteVanaColors.ecoGreen,
      borderOnSurface,
      3.5 * unit,
    );
  }

  @override
  bool shouldRepaint(covariant _RouteVanaMarkPainter oldDelegate) =>
      oldDelegate.darkBackground != darkBackground;
}
