# Uso de dublês

Use fake ou mock para fronteira externa: banco de dados em teste rápido, chamada de rede em teste de interface, relógio em regra temporal. Para provar persistência e health, inclua teste separado com o banco de dados real. Não simule toda a aplicação nem verifique apenas ordem de chamadas internas. Teste a resposta HTTP e o estado visível que o usuário observa.
