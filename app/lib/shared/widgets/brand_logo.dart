import 'package:flutter/widgets.dart';

import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/shared/widgets/brand_mark.dart';

/// The operator's uploaded logo (D-173), sized like [BrandMark] so it is
/// a drop-in replacement everywhere the mark appears.
///
/// Falls back to the vector mark when no logo is configured, while the
/// network image is still loading, or if the URL fails to load — a
/// missing asset never breaks a screen.
class BrandLogo extends StatelessWidget {
  const BrandLogo({super.key, this.size = 56});

  final double size;

  @override
  Widget build(BuildContext context) {
    final url = BrandScope.of(context).value.logoUrl;
    if (url == null) return BrandMark(size: size);
    return Image.network(
      url,
      width: size,
      height: size,
      fit: BoxFit.contain,
      errorBuilder: (_, __, ___) => BrandMark(size: size),
      loadingBuilder: (context, child, progress) =>
          progress == null ? child : BrandMark(size: size),
    );
  }
}
