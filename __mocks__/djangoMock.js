module.exports = {
  gettext: (text) => text,
  pgettext: (context, text) => text,
  ngettext: (singular, plural, count) => count === 1 ? singular : plural,
  interpolate: (fmt, data, named) => {
    if (named) {
      return fmt.replace(/%\((\w+)\)s/g, function (_, k) { return data[k] })
    }
    const values = Object.values(data)
    let index = 0
    return fmt.replace(/%s/g, function () {
      const value = values[index]
      index += 1
      return value === undefined ? '' : String(value)
    })
  }
}
