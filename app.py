import streamlit as st
import pandas as pd
import datetime
import time
import pywhatkit as kit
import traceback

# ========== CONFIGURAÇÕES ==========
STATUS_PRONTO = [
    'Preparado', 
    'Separação concluída', 
    'Vol. sep.', 
    'Volume alocado'
]

# ========== FUNÇÕES AUXILIARES ==========

def mapear_modelo_veicular(modelo):
    """Converte o modelo veicular da fila para o padrão do sistema"""
    mapeamento = {
        'CARRETA': 'CARRETA',
        'CARRETA TRUCADA': 'CARRETA',
        'CV6': 'CARRETA',
        'CV5': 'CARRETA',
        'TR22BP4': 'TRUCKÃO',
        'TR18BP3': 'TRUCK 18',
        'TR16BP3': 'TRUCK 16',
    }
    return mapeamento.get(modelo, modelo)

def ordenar_fila_por_tempo(fila_df):
    """Mantém a ordem original da fila (temporário)"""
    fila_df['Posicao_Recalculada'] = range(1, len(fila_df) + 1)
    return fila_df

# ========== FUNÇÕES DO SISTEMA ==========

def carregar_dados(cargas_file, capacidades_file, fila_file, contatos_file):
    """Carrega os arquivos Excel com validação de colunas"""
    cargas = pd.read_excel(cargas_file)
    capacidades = pd.read_excel(capacidades_file)
    contatos = pd.read_excel(contatos_file)
    
    # Forçar colunas de texto
    colunas_texto = ['Veículo', 'PERFIL', 'STATUS', 'PLACA', 'TRANSPORTADORA', 'Carga']
    for col in colunas_texto:
        if col in cargas.columns:
            cargas[col] = cargas[col].astype(str).str.strip()
            cargas[col] = cargas[col].replace('nan', '').replace('None', '')
    
    # Forçar colunas para numérico
    if 'Peso' in cargas.columns:
        cargas['Peso'] = pd.to_numeric(cargas['Peso'], errors='coerce').fillna(0)
    if 'Cubagem' in cargas.columns:
        cargas['Cubagem'] = pd.to_numeric(cargas['Cubagem'], errors='coerce').fillna(0)
    
    fila = pd.read_excel(fila_file)
    fila.columns = fila.columns.str.strip()
    
    colunas_esperadas = {
        'Modelo Veicular': 'Modelo Veicular',
        'Tração': 'Tração',
        'Reboques': 'Reboques',
        'Transportador': 'Transportador',
        'Motorista': 'Motorista',
        'Tempo na Fila': 'Tempo na Fila',
        'Posição': 'Posição'
    }
    
    for col in colunas_esperadas.values():
        if col not in fila.columns:
            st.error(f"❌ Coluna '{col}' não encontrada na planilha de fila!")
            st.error(f"Colunas disponíveis: {list(fila.columns)}")
            st.stop()
    
    fila['Tipo'] = fila['Modelo Veicular'].apply(mapear_modelo_veicular)
    fila = ordenar_fila_por_tempo(fila)
    
    return cargas, capacidades, fila, contatos

def filtrar_cargas_prontas(cargas):
    """Filtra apenas cargas prontas e sem placa alocada"""
    prontas = cargas[cargas['STATUS'].isin(STATUS_PRONTO)]
    prontas = prontas[prontas['PLACA'].isna() | (prontas['PLACA'] == '')]
    return prontas

def validar_veiculo(veiculo_roteirizacao, perfil_calculado):
    """Compara o veículo da roteirização com o calculado"""
    if pd.isna(veiculo_roteirizacao) or veiculo_roteirizacao == '':
        return 'ℹ️ Veículo não informado pela roteirização', perfil_calculado
    
    if str(veiculo_roteirizacao).strip() == str(perfil_calculado).strip():
        return '✅ OK', perfil_calculado
    else:
        return f'⚠️ Divergência: Roteirização sugeriu {veiculo_roteirizacao}, sistema calculou {perfil_calculado}', perfil_calculado

def sugerir_veiculo(peso, cubagem, perfil, capacidades, fila):
    """
    Sugere o melhor veículo com base no PERFIL calculado (peso/cubagem).
    """
    try:
        peso = float(peso)
        cubagem = float(cubagem)
    except:
        return None
    
    if peso > 25000:
        veiculos = fila[fila['Tipo'] == 'CARRETA']
        if not veiculos.empty:
            return veiculos.iloc[0]
    
    perfis_compativeis = []
    perfil_str = str(perfil).upper().strip()
    
    if 'TRUCK 16' in perfil_str or 'TRUCK16' in perfil_str:
        perfis_compativeis = ['TRUCK 16', 'TRUCK 18']
    elif 'TRUCK 18' in perfil_str or 'TRUCK18' in perfil_str:
        perfis_compativeis = ['TRUCK 18', 'TRUCKÃO']
    elif 'TRUCKÃO' in perfil_str or 'TRUCKAO' in perfil_str:
        perfis_compativeis = ['TRUCKÃO', 'CARRETA']
    elif 'CARRETA' in perfil_str:
        perfis_compativeis = ['CARRETA']
    elif 'REGIONAL' in perfil_str:
        perfis_compativeis = ['TRUCK 16', 'TRUCK 18']
    elif 'CONJUGADA' in perfil_str:
        perfis_compativeis = ['TRUCK 16', 'TRUCK 18', 'TRUCKÃO']
    else:
        if peso <= 3000 and cubagem <= 15:
            perfis_compativeis = ['TRUCK 16']
        elif peso <= 7000 and cubagem <= 30:
            perfis_compativeis = ['TRUCK 16', 'TRUCK 18']
        elif peso <= 13000 and cubagem <= 35:
            perfis_compativeis = ['TRUCK 18', 'TRUCKÃO']
        elif peso <= 17500 and cubagem <= 43:
            perfis_compativeis = ['TRUCKÃO', 'CARRETA']
        else:
            perfis_compativeis = ['CARRETA']
    
    for _, veiculo in fila.iterrows():
        tipo_veiculo = veiculo.get('Tipo', veiculo.get('Modelo Veicular'))
        if tipo_veiculo in perfis_compativeis:
            capacidade = capacidades[capacidades['Tipo'] == tipo_veiculo]
            if not capacidade.empty:
                peso_max = capacidade.iloc[0]['Peso_Maximo_kg']
                cubagem_max = capacidade.iloc[0]['Cubagem_Maxima_m3']
                if peso <= peso_max and cubagem <= cubagem_max:
                    veiculo_dict = veiculo.to_dict()
                    veiculo_dict['Placa'] = veiculo.get('Tração', veiculo.get('Placa'))
                    veiculo_dict['Tipo'] = tipo_veiculo
                    veiculo_dict['Transportadora'] = veiculo.get('Transportador', veiculo.get('Transportadora'))
                    return veiculo_dict
    return None

def alocar_cargas(cargas_prontas, capacidades, fila):
    """Executa a alocação com validação de divergência"""
    alocacoes = []
    for _, carga in cargas_prontas.iterrows():
        peso = carga['Peso']
        cubagem = carga['Cubagem']
        veiculo_roteirizacao = carga.get('Veículo', None)
        perfil_calculado = carga['PERFIL']
        
        status_alerta, perfil_usado = validar_veiculo(veiculo_roteirizacao, perfil_calculado)
        veiculo = sugerir_veiculo(peso, cubagem, perfil_usado, capacidades, fila)
        
        if veiculo is not None:
            alocacoes.append({
                'Carga': carga['Carga'],
                'Placa_Sugerida': veiculo['Placa'],
                'Tipo': veiculo['Tipo'],
                'Transportadora': veiculo['Transportadora'],
                'Veículo_Roteirizacao': veiculo_roteirizacao if not pd.isna(veiculo_roteirizacao) else '-',
                'PERFIL_Calculado': perfil_calculado,
                'Status_Alerta': status_alerta
            })
            fila = fila[fila['Tração'] != veiculo['Placa']]
        else:
            alocacoes.append({
                'Carga': carga['Carga'],
                'Placa_Sugerida': None,
                'Tipo': None,
                'Transportadora': None,
                'Veículo_Roteirizacao': veiculo_roteirizacao if not pd.isna(veiculo_roteirizacao) else '-',
                'PERFIL_Calculado': perfil_calculado,
                'Status_Alerta': '❌ Sem veículo disponível'
            })
    
    return pd.DataFrame(alocacoes)

def gerar_mensagens(alocacoes, contatos):
    """Gera mensagens agrupadas por transportadora"""
    alocacoes_com_veiculo = alocacoes[alocacoes['Placa_Sugerida'].notna()]
    if alocacoes_com_veiculo.empty:
        st.warning("⚠️ Nenhuma alocação com veículo encontrada.")
        return pd.DataFrame()
    
    st.info(f"📋 {len(alocacoes_com_veiculo)} cargas alocadas com veículo.")
    
    agrupado = alocacoes_com_veiculo.groupby('Transportadora')
    mensagens = []
    
    for transportadora, grupo in agrupado:
        if transportadora is None or transportadora == '' or pd.isna(transportadora):
            st.warning(f"⚠️ Cargas sem transportadora definida: {len(grupo)} cargas")
            continue
        
        telefone = contatos[contatos['Transportadora'] == transportadora]['Telefone']
        if telefone.empty:
            st.warning(f"⚠️ Telefone não encontrado para transportadora: {transportadora}")
            continue
        
        telefone = str(telefone.iloc[0]).strip()
        
        data_hoje = datetime.datetime.now().strftime('%d/%m/%Y')
        msg = f"🧾 PROGRAMACÃO DO DIA {data_hoje}\n"
        msg += f"Transportadora: {transportadora}\n"
        msg += "-" * 30 + "\n"
        for _, linha in grupo.iterrows():
            msg += f"🚛 Carga {linha['Carga']} → Placa {linha['Placa_Sugerida']}\n"
        msg += "-" * 30 + "\n✅ Favor confirmar recebimento."
        
        mensagens.append({
            'Transportadora': transportadora,
            'Telefone': telefone,
            'Mensagem': msg
        })
    
    if mensagens:
        st.success(f"✅ {len(mensagens)} mensagens geradas!")
    else:
        st.warning("⚠️ Nenhuma mensagem gerada. Verifique os contatos.")
    
    return pd.DataFrame(mensagens)

# ========== FUNÇÃO DE ENVIO MELHORADA ==========
def enviar_mensagens(mensagens):
    """Envia mensagens via WhatsApp Web usando PyWhatKit com método robusto"""
    if mensagens.empty:
        return
    
    progresso = st.progress(0)
    status_texto = st.empty()
    
    for i, msg in mensagens.iterrows():
        try:
            telefone = str(msg['Telefone']).strip()
            telefone = telefone.replace(" ", "").replace("-", "").replace("(", "").replace(")", "").replace(".", "")
            
            # Formatar telefone para o PyWhatKit
            if not telefone.startswith('+'):
                if telefone.startswith('55'):
                    telefone = '+' + telefone
                else:
                    telefone = '+55' + telefone
            
            if len(telefone) < 13:
                status_texto.warning(f"⚠️ Telefone {telefone} incompleto. Pulando...")
                continue
            
            status_texto.info(f"📤 Enviando para {msg['Transportadora']}...")
            
            # 🔥 CALCULAR HORÁRIO
            agora = datetime.datetime.now()
            hora = agora.hour
            minuto = agora.minute + 1
            if minuto >= 60:
                minuto -= 60
                hora += 1
            
            # 🔥 ENVIAR USANDO PYWHATKIT
            # Usar wait_time de 30 segundos para garantir carregamento
            kit.sendwhatmsg(telefone, msg['Mensagem'], hora, minuto, wait_time=30, tab_close=True)
            
            status_texto.success(f"✅ Mensagem enviada para {msg['Transportadora']}")
            time.sleep(5)  # Aguarda entre envios
            
        except Exception as e:
            status_texto.error(f"❌ Erro ao enviar para {msg['Transportadora']}: {e}")
            time.sleep(3)
        
        progresso.progress((i + 1) / len(mensagens))
    
    status_texto.success("✅ Todas as mensagens foram enviadas!")

# ========== INTERFACE STREAMLIT ==========

st.set_page_config(page_title="Sistema de Alocação", page_icon="🚛", layout="wide")

st.title("🚛 Sistema de Alocação Inteligente")
st.markdown("---")

with st.sidebar:
    st.header("📁 Carregar Arquivos")
    cargas_file = st.file_uploader("Planilha de Cargas (Encosta)", type=['xlsx'])
    capacidades_file = st.file_uploader("Planilha de Capacidades", type=['xlsx'])
    fila_file = st.file_uploader("Planilha da Fila de Veículos", type=['xlsx'])
    contatos_file = st.file_uploader("Planilha de Contatos", type=['xlsx'])
    st.markdown("---")
    st.caption("Desenvolvido por [Seu Nome]")

if cargas_file and capacidades_file and fila_file and contatos_file:
    try:
        with st.spinner("Carregando dados..."):
            cargas, capacidades, fila, contatos = carregar_dados(cargas_file, capacidades_file, fila_file, contatos_file)
        
        st.success(f"✅ Dados carregados! Cargas: {len(cargas)} | Capacidades: {len(capacidades)} | Fila: {len(fila)} | Contatos: {len(contatos)}")
        
        with st.expander("👁️ Ver prévia dos dados carregados"):
            st.subheader("📄 Cargas (Encosta)")
            st.dataframe(cargas.head(10))
            st.subheader("📄 Capacidades")
            st.dataframe(capacidades)
            st.subheader("📄 Fila de Veículos (mapeada)")
            st.dataframe(fila[['Modelo Veicular', 'Tipo', 'Tração', 'Transportador']].head(20))
            st.subheader("📄 Contatos")
            st.dataframe(contatos)
        
        cargas_prontas = filtrar_cargas_prontas(cargas)
        
        col1, col2, col3 = st.columns(3)
        col1.metric("📦 Total de Cargas", len(cargas))
        col2.metric("✅ Cargas Prontas", len(cargas_prontas))
        col3.metric("🚛 Veículos na Fila", len(fila))
        
        if len(cargas_prontas) == 0:
            st.warning("⚠️ Nenhuma carga pronta para alocação.")
        else:
            if st.button("⚡ Alocar Veículos", use_container_width=True):
                with st.spinner(f"Alocando {len(cargas_prontas)} cargas..."):
                    resultado = alocar_cargas(cargas_prontas, capacidades, fila.copy())
                
                st.session_state['resultado'] = resultado
                st.session_state['alocacao_realizada'] = True
                st.success("✅ Alocação concluída!")
        
        if 'resultado' in st.session_state:
            st.subheader("📋 Resultado da Alocação")
            
            df_resultado = st.session_state['resultado']
            
            def colorir_status(val):
                if '✅' in str(val):
                    return 'background-color: #d4edda'
                elif '⚠️' in str(val):
                    return 'background-color: #fff3cd'
                elif '❌' in str(val):
                    return 'background-color: #f8d7da'
                return ''
            
            st.dataframe(
                df_resultado.style.map(colorir_status, subset=['Status_Alerta']),
                width='stretch'
            )
            
            alocadas = df_resultado[df_resultado['Placa_Sugerida'].notna()]
            nao_alocadas = df_resultado[df_resultado['Placa_Sugerida'].isna()]
            
            col1, col2, col3 = st.columns(3)
            col1.metric("✅ Alocadas", len(alocadas))
            col2.metric("❌ Não Alocadas", len(nao_alocadas))
            col3.metric("📊 Taxa", f"{len(alocadas)/len(df_resultado)*100:.1f}%" if len(df_resultado) > 0 else "0%")
            
            if len(alocadas) > 0:
                if st.button("📤 Enviar WhatsApp", use_container_width=True):
                    mensagens = gerar_mensagens(df_resultado, contatos)
                    if not mensagens.empty:
                        st.info(f"📤 {len(mensagens)} mensagens serão enviadas.")
                        enviar_mensagens(mensagens)
                        st.success("✅ Envio concluído!")
                    else:
                        st.warning("⚠️ Nenhuma mensagem gerada para enviar.")
            
    except Exception as e:
        st.error("❌ Erro ao processar arquivos:")
        st.code(traceback.format_exc())
else:
    st.info("👈 Carregue os 4 arquivos na barra lateral para começar")