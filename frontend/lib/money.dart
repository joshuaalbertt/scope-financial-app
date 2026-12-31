// Format API decimal strings without floating-point conversion.
// The request body always uses the original amount, never this label.
String? displayMoney(String currency, String raw) {
  final match = RegExp(
    r'^(-?)([0-9]{1,17})(?:\.([0-9]{1,2}))?$',
  ).firstMatch(raw);
  if (match == null || !RegExp(r'^[A-Z]{3}$').hasMatch(currency)) return null;
  final rupiah = currency == 'IDR';
  final unit = rupiah ? 'Rp' : '$currency ';
  final whole = match[2]!.replaceFirst(RegExp(r'^0+(?=[0-9])'), '');
  final digits = whole.replaceAll(
    RegExp(r'(?<=[0-9])(?=(?:[0-9]{3})+$)'),
    rupiah ? '.' : ',',
  );
  final fraction = (match[3] ?? '').padRight(2, '0');
  final suffix = rupiah && fraction == '00'
      ? ''
      : "${rupiah ? ',' : '.'}$fraction";
  return '${match[1]}$unit$digits$suffix';
}
