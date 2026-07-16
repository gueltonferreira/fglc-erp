import { z } from 'zod'

export const passwordField = z
  .string()
  .min(8, 'Mínimo 8 caracteres')
  .refine((v) => /[A-Z]/.test(v), 'Deve conter uma letra maiúscula')
  .refine((v) => /[a-z]/.test(v), 'Deve conter uma letra minúscula')
  .refine((v) => /\d/.test(v), 'Deve conter um número')

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, 'Obrigatório'),
    new_password: passwordField,
    confirm_password: z.string().min(1, 'Obrigatório'),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: 'As palavras-passe não coincidem',
    path: ['confirm_password'],
  })

export type ChangePasswordFormData = z.infer<typeof changePasswordSchema>
