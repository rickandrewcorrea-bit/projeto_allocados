import pywhatkit as kit
import datetime

# 🔴 SUBSTITUA PELO SEU NÚMERO COM DDD
# Exemplo: +5511999999999
numero = "+5511989661798"  # ← MUDE AQUI

mensagem = "🧪 Teste do sistema de alocação! O WhatsApp está funcionando. 🚀"

agora = datetime.datetime.now()
hora = agora.hour
minuto = agora.minute + 2

print(f"📤 Enviando para {numero} às {hora}:{minuto}...")
kit.sendwhatmsg(numero, mensagem, hora, minuto)
print("✅ Mensagem enviada!")