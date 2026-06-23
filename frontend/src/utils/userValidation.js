export const PHONE_PATTERN = /^1\d{10}$/
export const PHONE_VALIDATION_MESSAGE = '手机号必须为11位数字，且以1开头'
export const PASSWORD_MIN_LENGTH = 6
export const PASSWORD_MAX_LENGTH = 20
export const PASSWORD_PATTERN = /^[A-Za-z0-9]+$/
export const PASSWORD_VALIDATION_MESSAGE =
  `密码长度为${PASSWORD_MIN_LENGTH}-${PASSWORD_MAX_LENGTH}位，且只能包含字母或数字`

export function isValidPhone(value) {
  const phone = String(value || '').trim()
  if (!phone) return true
  return PHONE_PATTERN.test(phone)
}

export function isValidPassword(value) {
  const pwd = String(value || '').trim()
  if (!pwd) return true
  return (
    pwd.length >= PASSWORD_MIN_LENGTH
    && pwd.length <= PASSWORD_MAX_LENGTH
    && PASSWORD_PATTERN.test(pwd)
  )
}

export function phoneValidator(_rule, value, callback) {
  const phone = String(value || '').trim()
  if (!phone) {
    callback()
    return
  }
  if (!PHONE_PATTERN.test(phone)) {
    callback(new Error(PHONE_VALIDATION_MESSAGE))
    return
  }
  callback()
}

export function createPasswordValidator({ required = false } = {}) {
  return (_rule, value, callback) => {
    const pwd = String(value || '').trim()
    if (!pwd) {
      if (required) {
        callback(new Error('请输入密码'))
        return
      }
      callback()
      return
    }
    if (!isValidPassword(pwd)) {
      callback(new Error(PASSWORD_VALIDATION_MESSAGE))
      return
    }
    callback()
  }
}
